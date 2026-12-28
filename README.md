# DateScheduler - Domoticz plugin

Pauses an automation between a start date and an end date, like the "skip alarm" feature of the Android Clock app. Only dates are handled, there is no time of day.

- The pause starts on the start date at 00:00.
- The end date is inclusive: the automation resumes the next day at 00:00.
- The state is recomputed every 30 seconds and survives a restart (stored with Domoticz.Configuration).

Written for Domoticz 2026.4 (plugin WebSocket channel).

## Created devices

| Unit | Name   | Type   | Purpose                                                              |
|------|--------|--------|----------------------------------------------------------------------|
| 1    | Pause  | Switch | On = pause active, Off = normal operation                            |
| 2    | Status | Text   | e.g. "Paused from 2026-12-30 to 2027-01-04 (resumes on 2027-01-05)"  |

States shown in the page: No pause scheduled, Pending, Paused, Done.

Manual use of the Pause switch:
- Off while a pause is active: "resume now" (the schedule is cleared). A future pause is left untouched.
- On: the pause starts today and ends on the planned end date, or today if there is none.

## Installation (Docker)

1. Copy the folder into the plugins directory:

       cp -r DateScheduler /opt/docker_domoticz/userdata/plugins/

2. Restart Domoticz:

       docker restart domoticz

3. Setup > Hardware: add a hardware of type "Date Scheduler" with a meaningful name, e.g. "Heating pause".
4. The page is installed automatically in www/templates. Open it with either:
   - the direct URL: http://DOMOTICZ_IP:8080/#/Custom/DateScheduler
   - the Custom menu: it is hidden by default. Enable it in Setup > More Options > Users, select your user, tick "Custom" in Active Menus, click Update, then reload the browser page (Ctrl+F5). Without any Domoticz user defined, the menu never shows up: use the direct URL.

One instance handles one device to pause. To manage several, add several hardware entries: the page shows one card per instance.

Docker note: www/templates is not persistent in the container, but the plugin copies the page again on every start.

## Use in scripts

The exact device name is shown in Setup > Devices (it may be prefixed with the hardware name).

Lua:

    commandArray = {}
    if otherdevices['Pause'] == 'On' then
        return commandArray   -- automation paused
    end
    -- ... normal automation ...
    return commandArray

dzVents:

    if domoticz.devices('Pause').state == 'On' then return end

Blockly: add the condition "Pause = Off" before the action.

## Troubleshooting

- Set Debug = True in the hardware settings, then check Setup > Log.
- "Domoticz www folder not found, page DateScheduler.html not installed": the page could not be copied. Copy it manually to /opt/domoticz/www/templates/ inside the container.
- The page says "No DateScheduler plugin instance is responding": check that the hardware is enabled and that the logged-in user has at least "Switcher" rights (required to send commands to the plugin).
