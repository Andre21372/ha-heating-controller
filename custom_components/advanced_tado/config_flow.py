"""Local-only rooms or an explicitly authorized cloud account."""
import json
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector, entity_registry, device_registry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from .tado.local import discover
from .tado.discovery import scan_local_bridges, verify_local_bridge
from .tado.authorization import authorized_pairing
from .tado.room_source import RoomSelection
from .tado.pairing_store import private_pairing_store
import asyncio
from .runtime import CloudRuntime
from .mapping import homes, zones
from .battery import tado_battery_device_ids
from .battery_alerts import mobile_services

class HeatingConfigFlow(config_entries.ConfigFlow, domain='advanced_tado'):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BatteryOptionsFlow()
    async def async_step_user(self, user_input=None):
        return self.async_show_menu(step_id='user', menu_options=['room','cloud','household','direct_discovery','direct_add'])

    async def async_step_direct_add(self, user_input=None):
        """Opt in to persistent read-only room setup, separate from preview."""
        self.direct_persist = True
        return await self.async_step_direct_discovery(user_input)

    async def async_step_direct_discovery(self, user_input=None):
        """Read-only bridge discovery preview; never create a live entry."""
        from homeassistant.components import zeroconf

        if user_input is None:
            return self.async_show_form(step_id='direct_discovery', data_schema=vol.Schema({}))
        try:
            instance = await zeroconf.async_get_async_instance(self.hass)
            self.direct_candidates = await scan_local_bridges(instance)
        except Exception:
            return self.async_abort(reason='direct_discovery_failed')
        if not self.direct_candidates:
            return self.async_abort(reason='direct_no_bridges')
        return await self.async_step_direct_bridge()

    async def async_step_direct_bridge(self, user_input=None):
        if user_input is not None:
            if user_input.get('bridge') not in self.direct_candidates:
                return self.async_abort(reason='direct_invalid_bridge')
            self.direct_bridge_id = user_input['bridge']
            return await self.async_step_direct_authorize()
        return self.async_show_form(step_id='direct_bridge', data_schema=vol.Schema({
            vol.Required('bridge'): vol.In({
                identity: f"{candidate['name']} ({identity})"
                for identity, candidate in self.direct_candidates.items()
            }),
        }))

    async def async_step_direct_authorize(self, user_input=None):
        """Verify supplied credentials; retain only for explicit persistent setup."""
        from homeassistant.components import zeroconf

        if user_input is not None:
            try:
                credentials = authorized_pairing(
                    self.direct_bridge_id, json.loads(user_input['pairing']),
                    confirmed=user_input.get('confirmed'))
            except (ValueError, TypeError):
                return self.async_abort(reason='direct_invalid_pairing')
            try:
                instance = await zeroconf.async_get_async_instance(self.hass)
                services = await verify_local_bridge(instance, self.direct_bridge_id,
                                                     credentials, confirmed=True)
            except Exception:
                return self.async_abort(reason='direct_verification_failed')
            if getattr(self, 'direct_persist', False):
                self._direct_pending_pairing = credentials
            self.direct_selection = RoomSelection(self.direct_bridge_id, services)
            return await self.async_step_direct_thermostat()
        return self.async_show_form(step_id='direct_authorize', data_schema=vol.Schema({
            vol.Required('pairing'): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            vol.Required('confirmed', default=False): selector.BooleanSelector(),
        }))

    def _direct_assigned(self):
        return {(entry.data['aid'], entry.data['iid']) for entry in self._async_current_entries()
                if entry.data.get('bridge_id') == self.direct_bridge_id
                and 'aid' in entry.data and 'iid' in entry.data}

    async def async_step_direct_thermostat(self, user_input=None):
        assigned = self._direct_assigned()
        if user_input is not None:
            try:
                mapping = self.direct_selection.select(user_input['thermostat'], assigned)
            except ValueError:
                return self.async_abort(reason='direct_invalid_thermostat')
            if getattr(self, 'direct_persist', False):
                self._direct_mapping = mapping
                return await self.async_step_direct_confirm()
            return self.async_abort(reason='direct_preview_complete')
        choices = self.direct_selection.choices(assigned)
        if not choices:
            return self.async_abort(reason='direct_no_thermostats')
        return self.async_show_form(step_id='direct_thermostat', data_schema=vol.Schema({
            vol.Required('thermostat'): vol.In(choices),
        }))

    async def async_step_direct_confirm(self, user_input=None):
        """Explicit consent to save an authorized pairing and a passive room."""
        if user_input is None:
            return self.async_show_form(step_id='direct_confirm', data_schema=vol.Schema({
                vol.Required('name'): vol.All(str, vol.Strip, vol.Length(min=1)),
                vol.Required('save_pairing', default=False): selector.BooleanSelector(),
            }))
        credentials = self._direct_pending_pairing
        del self._direct_pending_pairing
        if user_input.get('save_pairing') is not True:
            return self.async_abort(reason='direct_storage_denied')
        mapping = self._direct_mapping
        identity = (mapping['aid'], mapping['iid'])
        await self.async_set_unique_id(f"direct:{mapping['bridge_id']}:{identity[0]}:{identity[1]}")
        self._abort_if_unique_id_configured()
        lock = self.hass.data.setdefault('advanced_tado_pairing_lock', asyncio.Lock())
        async with lock:
            if identity in self._direct_assigned():
                return self.async_abort(reason='direct_invalid_thermostat')
            try:
                store = private_pairing_store(self.hass, mapping['bridge_id'])
                existing = await store.load()
                if existing is None:
                    await store.save(credentials, confirmed=True)
                elif existing != credentials:
                    return self.async_abort(reason='direct_pairing_conflict')
            except Exception:
                return self.async_abort(reason='direct_storage_failed')
            return self.async_create_entry(title=user_input['name'], data=dict(mapping, kind='direct_room'))

    async def async_step_household(self, user_input=None):
        await self.async_set_unique_id('household')
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title='Heating household',data={'kind':'household'},options=user_input)
        return self.async_show_form(step_id='household',data_schema=household_schema({}))

    async def async_step_room(self, user_input=None):
        allowed = discover(entity_registry.async_get(self.hass).entities.values(), device_registry.async_get(self.hass).async_get)
        if not allowed:
            return self.async_abort(reason='no_tado_homekit')
        if user_input is not None:
            if user_input['thermostat'] not in allowed:
                return self.async_abort(reason='no_tado_homekit')
            extra=set(user_input.get('battery_devices',[]))
            if extra != tado_battery_device_ids(extra, device_registry.async_get(self.hass).async_get):
                return self.async_abort(reason='invalid_battery_devices')
            await self.async_set_unique_id(user_input['thermostat'])
            self._abort_if_unique_id_configured()
            self.room_data = dict(user_input, kind='room')
            self.accounts = [e for e in self._async_current_entries() if e.data.get('kind')=='cloud' and e.entry_id in self.hass.data.get('advanced_tado',{})]
            if self.accounts:
                return await self.async_step_link()
            return self.async_create_entry(title=user_input['name'], data=self.room_data)
        return self.async_show_form(step_id='room', data_schema=vol.Schema({
            vol.Required('name'): str,
            vol.Required('thermostat'): selector.EntitySelector(selector.EntitySelectorConfig(domain='climate', include_entities=allowed)),
            vol.Optional('window'): selector.EntitySelector(selector.EntitySelectorConfig(domain='binary_sensor')),
            vol.Optional('humidity'): selector.EntitySelector(selector.EntitySelectorConfig(domain='sensor')),
            vol.Optional('away'): selector.EntitySelector(selector.EntitySelectorConfig(domain='binary_sensor')),
            vol.Optional('vacation'): selector.EntitySelector(selector.EntitySelectorConfig(domain='binary_sensor')),
            vol.Optional('boost'): selector.EntitySelector(selector.EntitySelectorConfig(domain='binary_sensor')),
            vol.Optional('battery_devices'): selector.DeviceSelector(selector.DeviceSelectorConfig(multiple=True)),
            vol.Optional('battery_threshold',default=10): selector.NumberSelector(selector.NumberSelectorConfig(min=1,max=100,step=1,mode=selector.NumberSelectorMode.BOX)),
            vol.Optional('battery_notifications',default=False): selector.BooleanSelector(),
        }))

    async def async_step_link(self, user_input=None):
        account = self.accounts[0]
        runtime = self.hass.data['advanced_tado'][account.entry_id]
        if user_input is not None:
            zone = user_input['zone']
            if zone != 'none':
                self.room_data.update(cloud_entry=account.entry_id, zone_id=zone)
            return self.async_create_entry(title=self.room_data['name'], data=self.room_data)
        try:
            choices = zones(await runtime.read(f"/homes/{account.data['home_id']}/zones"))
        except Exception:
            choices = {}
        used = {e.data.get('zone_id') for e in self._async_current_entries() if e.data.get('cloud_entry')==account.entry_id}
        return self.async_show_form(step_id='link', data_schema=vol.Schema({vol.Required('zone',default='none'):vol.In({'none':'Local only', **{k:v for k,v in choices.items() if k not in used}})}))

    async def async_step_cloud(self, user_input=None):
        await self.async_set_unique_id('cloud_account')
        self._abort_if_unique_id_configured()
        self.runtime = CloudRuntime(Store(self.hass,1,'advanced_tado.cloud',private=True),async_get_clientsession(self.hass))
        try:
            await self.runtime.load()
            self.authorization = await self.runtime.auth.begin()
        except Exception:
            return self.async_abort(reason='cloud_error')
        return await self.async_step_authorize()

    async def async_step_authorize(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                if await self.runtime.auth.poll():
                    self.homes = homes(await self.runtime.read('/me'))
                    return await self.async_step_home()
                errors['base']='pending'
            except Exception:
                return self.async_abort(reason='cloud_error')
        return self.async_show_form(step_id='authorize', data_schema=vol.Schema({}), errors=errors, description_placeholders={k:str(v) for k,v in self.authorization.items() if k in ('user_code','verification_uri')})

    async def async_step_home(self, user_input=None):
        if not self.homes:
            return self.async_abort(reason='cloud_error')
        if user_input is not None:
            return self.async_create_entry(title='Tado cloud', data={'kind':'cloud','home_id':user_input['home']})
        return self.async_show_form(step_id='home',data_schema=vol.Schema({vol.Required('home'):vol.In(self.homes)}))


class BatteryOptionsFlow(config_entries.OptionsFlow):
    """Change battery settings without replacing room identity or schedule."""
    async def async_step_init(self, user_input=None):
        if self.config_entry.data.get('kind') == 'household':
            return await self.async_step_household(user_input)
        if self.config_entry.data.get('kind') != 'room':
            return self.async_abort(reason='room_only')
        current={**self.config_entry.data, **self.config_entry.options}
        get_device=device_registry.async_get(self.hass).async_get
        errors={}
        recipients=mobile_services(self.hass.services.async_services().get('notify',{}))
        if user_input is not None:
            extra=set(user_input['battery_devices'])
            if extra != tado_battery_device_ids(extra,get_device):
                errors['battery_devices']='invalid_battery_devices'
            elif not set(user_input.get('battery_mobile_recipients',[])).issubset(recipients):
                errors['battery_mobile_recipients']='invalid_mobile_recipients'
            else:
                return self.async_create_entry(title='',data={**self.config_entry.options, **user_input})
        return self.async_show_form(step_id='init',errors=errors,data_schema=vol.Schema({
            vol.Required('battery_devices',default=sorted(tado_battery_device_ids(current.get('battery_devices',[]),get_device))): selector.DeviceSelector(selector.DeviceSelectorConfig(multiple=True)),
            vol.Required('battery_threshold',default=current.get('battery_threshold',10)): selector.NumberSelector(selector.NumberSelectorConfig(min=1,max=100,step=1,mode=selector.NumberSelectorMode.BOX)),
            vol.Required('battery_notifications',default=current.get('battery_notifications',False)): selector.BooleanSelector(),
            vol.Optional('battery_mobile_recipients',default=current.get('battery_mobile_recipients',[])): selector.SelectSelector(selector.SelectSelectorConfig(options=sorted(set(recipients)|set(current.get('battery_mobile_recipients',[]))),multiple=True)),
        }))

    async def async_step_household(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title='',data=user_input)
        return self.async_show_form(step_id='household',data_schema=household_schema(self.config_entry.options))

def household_schema(current):
    """One optional outdoor source and one optional presence source for the home."""
    fields={}
    for key,config in (
        ('outdoor_temperature',selector.EntitySelectorConfig(domain='sensor',device_class='temperature')),
        ('presence',selector.EntitySelectorConfig(domain='binary_sensor')),
    ):
        marker=vol.Optional(key,description={'suggested_value':current[key]} if key in current else {})
        fields[marker]=selector.EntitySelector(config)
    return vol.Schema(fields)
