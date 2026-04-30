# Tehalka

> An AI coding agent that lives in your terminal. Like Claude Code,
> but powered by **gpt-oss:20b** through the **CCIL Ollama gateway**.

Tehalka (तहलका — *sensation*) is a single-binary developer companion that
plans, edits, runs and tests code on your behalf. Tell it what you want;
it picks up tools, drives your shell, scaffolds whole projects, and hands
the result back working.

```
   _____      _           _ _
  |_   _|__  | |__   __ _| | | ____ _
    | |/ _ \ | '_ \ / _` | | |/ / _` |
    | |  __/ | | | | (_| | |   < (_| |
    |_|\___| |_| |_|\__,_|_|_|\_\__,_|
```

## Features

- **AI agent loop** with native tool-calling against any Ollama-compatible
  endpoint. Default gateway: `https://ollamagw.ccilindia.net`, model
  `gpt-oss:20b`.
- **Real system access** through carefully scoped tools — `read_file`,
  `write_file`, `edit_file`, `list_dir`, `bash`, `grep`, `search_files`,
  `scaffold_project`, `todo_write`, `fetch_url`, `finish`.
- **Session management.** Every chat is persisted to
  `~/.tehalka/sessions/<id>.json`. Resume, list, rename, delete.
- **Persistent prompt history** at `~/.tehalka/history.txt` — up-arrow
  recall across sessions, like a real shell.
- **Project scaffolding** for `python-cli`, `flask-api`, `fastapi`,
  `data-science`, `node-cli`, `static-site` templates.
- **Approval gates** on every destructive tool call (`write_file`,
  `edit_file`, `bash`, `scaffold_project`). Toggle with `/auto on`.
- **Streaming UI** built on `rich` and `prompt_toolkit` — markdown rendering,
  syntax highlighting, panelled tool I/O.
- **Slash commands** for everything you'd expect in a REPL
  (`/sessions`, `/resume`, `/cwd`, `/model`, `/!shell-cmd`, …).

## Install

```bash
pip install -r requirements.txt
pip install -e .
```

## Configure

The defaults already point at the CCIL gateway; you only need an API key
if your gateway demands one:

```bash
export TEHALKA_API_KEY="..."           # if needed
export TEHALKA_MODEL="gpt-oss:20b"     # optional override
export TEHALKA_GATEWAY="https://ollamagw.ccilindia.net"
```

A persistent JSON config can also live at `~/.tehalka/config.json`:

```json
{
  "gateway": "https://ollamagw.ccilindia.net",
  "model": "gpt-oss:20b",
  "temperature": 0.2,
  "auto_approve": false,
  "max_tool_iterations": 25
}
```

## Use

Interactive REPL:

```bash
tehalka
# or
python -m tehalka
```

One-shot prompt:

```bash
tehalka -p "scaffold a fastapi project called billing and run its tests"
```

Resume your last conversation:

```bash
tehalka -r last
```

Manage sessions:

```bash
tehalka sessions
tehalka rename <id> "billing api spike"
tehalka delete <id>
```

## Slash commands inside the REPL

| command | what it does |
|---------|--------------|
| `/help` | show all commands |
| `/new [title]` | start a fresh session |
| `/sessions` | list saved sessions |
| `/resume <id\|last>` | resume a session |
| `/rename <id> <title>` | rename |
| `/delete <id>` | delete |
| `/clear` | drop in-memory history |
| `/cwd [path]` | show / change working directory |
| `/model <name>` | switch model on the fly |
| `/auto on\|off` | toggle auto-approval |
| `/tools` | list registered tools |
| `/todos` | show the agent's task list |
| `/save` | force-save current session |
| `/!cmd` | run a shell command directly |
| `/exit` | leave |

## Architecture

```
tehalka/
├── cli.py        argparse + REPL + slash commands
├── agent.py      tool-calling loop (stream → call → tool → repeat)
├── llm.py        Ollama /api/chat streaming client
├── session.py    JSON-on-disk session store
├── history.py    prompt_toolkit FileHistory wrapper
├── config.py     env + JSON config
├── prompts.py    the system prompt
├── ui.py         rich-based output helpers
└── tools/
    ├── base.py
    ├── file_tools.py
    ├── bash_tool.py
    ├── search_tools.py
    ├── project_tool.py
    ├── todo_tool.py
    └── misc_tools.py
```

The agent loop is the interesting bit — see `tehalka/agent.py`. Every
turn streams an assistant reply, executes any `tool_calls` it produced,
appends the tool output back into the message list, and re-prompts the
model until it stops requesting tools (or calls `finish`).

## Safety

- Destructive tools (`write_file`, `edit_file`, `bash`, `scaffold_project`)
  go through an approver. Default behaviour is to ask. `--auto` or
  `/auto on` opts in to autonomous operation.
- Hard-blocked shell patterns include `rm -rf /`, `dd if=… of=/dev/sd*`,
  `mkfs.*`, fork bombs, and writes to raw block devices.
- File reads are capped at 256 KiB and bash output at 64 KiB to keep the
  context tractable.
- Sessions and history are stored only on the local machine under
  `~/.tehalka/`.

## License

MIT.
