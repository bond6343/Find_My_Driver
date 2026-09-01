# Find_My_Driver

Static single-page app (`index.html`) for live location sharing between a driver
and riders, using Firebase Realtime Database + Leaflet maps. No build step, no
backend beyond Firebase — just open the HTML file / host it as-is.

Data shape in Firebase RTDB: `trips/{4-digit code}/driver` = `{ vehicle, lat, lng,
updated, expiresAt, ended }`, `trips/{code}/riders/{riderId}` = similar per rider.

## Torque Pro scripting notes (learned the hard way)

Torque Pro's CoreScript engine is JS-like but stricter than plain JavaScript/Rhino
in at least one way that isn't documented anywhere obvious:

- **A bare `return;` (no expression) fails to parse.** The script manager throws
  `parsing error in ';'` with a line:column pointing exactly at the semicolon
  after `return`. Every `return` must carry a value, e.g. `return null;` — or
  better, avoid early returns entirely and nest the guard conditions instead.
- Confirmed via Torque Pro's real "Manage Scripts" → Create script → Save flow.
  A separate "Script Log Viewer" the user tried first turned out to be
  unrelated/unreliable (returned byte-identical canned-looking error text across
  different inputs) — don't trust output from that; only Torque's own in-app
  script save validation is authoritative.
- Confirmed API surface for CoreScripts (from `onSensorRead(sensor)`):
  `sensor.getShortName()`, `sensor.getValue()`, `sensor.getUnit()`,
  `sensor.getPid()` (returns the PID as a string, matching whatever was typed
  into the Custom PID's "PID" field, e.g. `"221940"`). `Dialog.popup(title,
  message, button1Text, button2Text, button1Callback, button2Callback,
  onCancelledCallback)` works for non-blocking popups.
- GM transmission fluid temperature Custom PID (Mode 22, GMLAN/Global-A trucks):
  PID `221940`, header `7E2` (TCM), equation `A-40` for °C or `((A*9)/5)-40` for
  °F. Torque also ships this as part of the built-in "Pontiac/GM/Opel/Vauxhall"
  predefined PID set (Settings → Manage extra PIDs/Sensors → Add predefined set).
