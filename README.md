# Qyou

**One plain list of what you are working on. You decide the order.**

Work arrives from everywhere: ticket systems, email, chats and meetings. Qyou gathers it in one list that belongs to you. It is a queue, for you: hence the name.

### [Open Qyou →](https://patrickloseth.github.io/Qyou/)

Free, no account, and your tasks never leave your computer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/qyou-dark.png">
  <img src="images/qyou-light.png" alt="Qyou showing a list of example tasks, each with category, source, case number, title, tags and signals">
</picture>

## Get started

1. Open **[Qyou](https://patrickloseth.github.io/Qyou/)** in Microsoft Edge or Google Chrome on a computer.
2. Press the **install button** in the address bar to get Qyou in its own window, with its own icon.
3. Choose a **folder** for your tasks. A folder named *Qyou* in OneDrive or another synced folder is a good choice, because it is then backed up too.

A short tour with example tasks shows you around. Press `?` at any time for help.

## How it works

**Add.** Press `n` and type, or paste a link. Qyou reads links from Jira, ServiceNow, Outlook and Teams, and fills in the source, and the case number when the link has one.

**Sort.** The top task is the next one. Drag tasks into the order you will do them.

**Put away.** Not for today? Snooze it, and it comes back by itself, in its own place. Waiting for someone? Add their name, and it comes back as a follow-up.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/snooze-dark.png">
  <img src="images/snooze-light.png" alt="The Not now menu, with snooze until later today, tomorrow, next week or a chosen time, and move to backlog" width="300">
</picture>

**Finish.** Press `x`. Done tasks are kept, and old ones move to an archive you can search.

## When you need more

You can ignore all of this until the day you want it.

- **People and meetings.** Write `@Alex` to mark who to discuss a task with. Filter on Alex to see everything you need to raise, and what you are waiting for. Meeting mode hides the other names while you share your screen.
- **Templates.** For things you do the same way every time: fixed steps with dates, and a task that can only be closed when every step is done or marked as not needed.
- **Search and filters.** Search with `invoice | refund`, `-draft` or `"exact words"`, and change every task you see at once.
- **Your own set-up.** Your own categories, sources and fields, light and dark theme, larger text and higher contrast.
- **Your own language.** Qyou is in English. Other languages are available in [languages](languages), and you can also translate it yourself from inside the app. Press `g` to switch between English and your language.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/template-dark.png">
  <img src="images/template-light.png" alt="A task made from a template, with steps checked off, dates, and who and where for each step">
</picture>

## The keys worth knowing

| Key | What it does |
|---|---|
| `n` | New task |
| `j` `k` or arrows | Move up and down the list |
| `Enter` | Open or close a task |
| `Alt` + arrows | Move the task in the queue |
| `b` | Snooze |
| `x` | Done |
| `/` | Search |
| `Ctrl` + `Z` | Undo, while it is offered |
| `?` | Help, and all the other keys |

## Your data is yours

- **It stays with you.** Your tasks are saved in one file, `qyou.json`, in the folder you choose. There is no server, no account and no tracking.
- **You can check it.** The page tells the browser to block the connections it could use to send your tasks anywhere. It is one of the first lines of [`qyou.html`](qyou.html).
- **It is backed up.** Qyou keeps hourly and daily copies in the same folder, and you can restore one from the settings.
- **It can be locked.** Set a PIN, and encrypt the file with AES-256 if you like. Keep the recovery key safe: without it and the PIN, nobody can open an encrypted file, and that includes you.

The web address is only used to fetch Qyou itself. As with any website, the host (GitHub) can see that the page was visited, but never your tasks.

## Good to know

<details>
<summary><strong>Which browsers can I use?</strong></summary>

Microsoft Edge and Google Chrome on a computer. Other browsers, phones and tablets can open Qyou, but most of them cannot save to a folder. Your tasks are then kept in that browser only, and Qyou tells you so.
</details>

<details>
<summary><strong>Does it work without a network?</strong></summary>

Yes, once you have opened it the first time. New versions are fetched in the background and used the next time you start Qyou.
</details>

<details>
<summary><strong>Can I use it on two computers?</strong></summary>

Yes, with a synced folder such as OneDrive. Use one at a time. If the two versions ever differ, Qyou asks which to keep and saves the other.
</details>

<details>
<summary><strong>Can I use it without the web address?</strong></summary>

Yes. Qyou is a single file: download `qyou.html` from the [latest release](https://github.com/patrickloseth/Qyou/releases/latest) and open it in Edge or Chrome. If you also want an icon on your desktop, download `qyou.ico` to the same folder and look under **Settings → Desktop shortcut**.

To check that a copy someone sent you is the original, run `Get-FileHash .\qyou.html -Algorithm SHA256` in PowerShell and compare the result with this:

`qyou.html` 1.0.0: `90fd6b42d39f4dad13d4cb4286e7362aa511024dc76016b40d51c483d1f999d7`
</details>

<details>
<summary><strong>For developers</strong></summary>

Everything is in `qyou.html`: no dependencies and no build step. The script starts with a map of its parts.

- `qyou.html#selftest` runs the built-in checks, on a copy and never on your tasks.
- `python tests/tests.py qyou.html` runs the browser tests. It needs Python with Playwright.
- `python scripts/build_web.py qyou.html docs` makes the web version in `docs/`. Do not edit that folder by hand.
</details>

## What Qyou will never be

A project tool. There are no subtasks, no projects, no deadlines on everything and no notifications asking for attention. Nothing happens unless you make it happen.

## License

[MIT](LICENSE) © 2026 Patrick Løseth. Idea and product design: Patrick Løseth. Built with Claude.
