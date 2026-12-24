# Repository Guardian Chrome Extension

The first local-first extension increment is a standalone Manifest V3 extension. It does not depend on the Python CLI, a website, a backend, a database, an account, or a subscription.

## Features

- Popup with first-run setup and dashboard navigation.
- Standalone dashboard opened from the popup or Chrome extension options.
- Forest Night and Elderwood Light themes.
- English and Russian interface, selected on first run and editable later.
- Offline decorative design and system font stacks; no external font or image downloads.
- Local display profile, role, work areas, and tool selections.
- Local project create, list, detail, archive, and restore flows.
- Local project-template create, delete, and use flows.
- JSON export and validated JSON import.
- Disabled API adapter that always rejects requests and cannot send network traffic.

## Install as an unpacked extension

1. Open Chrome and navigate to `chrome://extensions`.
2. Enable **Developer mode**.
3. Choose **Load unpacked**.
4. Select this repository's `extension/` folder (the folder containing `manifest.json`).
5. Open the extension from the Chrome toolbar.

## Install in other browsers

### Mozilla Firefox

1. Open `about:debugging#/runtime/this-firefox`.
2. Choose **Load Temporary Add-on**.
3. Select `dist/repository-guardian-firefox/manifest.json` or unzip `dist/repository-guardian-firefox.zip` and select its `manifest.json`.

Temporary add-ons are removed when Firefox closes. Permanent listing is handled through addons.mozilla.org.

### Yandex Browser, Edge, Brave and Opera

Use the Chromium package:

1. Open the browser's extensions page.
2. Enable developer mode.
3. Choose **Load unpacked**.
4. Select `dist/repository-guardian-chromium` or unzip `dist/repository-guardian-chromium.zip`.

The Chromium package can also be used in Chrome.

No build step or package installation is required for this increment. Chrome loads the HTML, CSS, and JavaScript directly.

## Development checks

Node.js 18 or newer is sufficient.

```powershell
cd extension
npm test
npm run check
npm run build
```

`npm test` runs focused data-model and API-isolation tests. `npm run check` parses the JavaScript modules.

## Permissions

The manifest requests only:

- `storage` for `chrome.storage.local`

It requests no file, folder, tabs, scripting, notifications, clipboard, or `<all_urls>` access.

## Data behavior

Profile, preferences, projects, and templates are stored in the browser extension profile. They are not uploaded anywhere by this extension. Export/import operates only when the user selects it.

The extension does not create, read, rename, move, or delete project files. It does not start, call, or imitate the future backend API.
