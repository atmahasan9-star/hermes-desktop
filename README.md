# Hermes Desktop

Hermes Desktop is an early custom Wayland session for Arch Linux. Its session
uses Sway as the compositor and workspace manager, with a Hermes GTK4 dashboard
as the desktop home. It also provides an OpenAI-compatible chat connection and
a small local skill registry.

Skills are explicit Python tools. Hermes can inspect visible files in its
workspace and read UTF-8 project files; it must ask before running any command.
Commands use an argument list (not a shell string), run in the workspace, and
have a 60-second timeout. Set `HERMES_WORKSPACE` to choose that directory; it
defaults to `~/Projects`. Chat and tool results are sent to the configured
endpoint (local Ollama by default); review your provider's privacy policy
before using a remote endpoint.

## Requirements

- Arch Linux with a Wayland session
- Python 3.12+
- `gtk4`, `python-gobject`, and `sway` from the Arch repositories
- A chat-completions endpoint, such as Ollama running locally

## Install on Arch Linux

```sh
git clone https://github.com/atmahasan9-star/hermes-desktop.git
cd hermes-desktop
makepkg -si
```

Select **Hermes Desktop** in your display manager's session menu. To start it
from an existing Wayland terminal, run `hermes-desktop-session`.

For the default local model, install and start Ollama separately, then fetch
the configured model:

```sh
sudo pacman -S ollama
sudo systemctl enable --now ollama.service
ollama pull qwen2.5:7b
```

By default, chat requests go to `http://127.0.0.1:11434/v1/chat/completions`
using model `qwen2.5:7b`. Configure a different OpenAI-compatible endpoint or
model with:

```sh
export HERMES_API_URL="http://127.0.0.1:11434/v1/chat/completions"
export HERMES_MODEL="qwen2.5:7b"
export HERMES_API_KEY="..." # optional for local providers
```

The current build is an alpha session: Sway provides window and workspace
management, while Hermes provides the dashboard and agent UI. The custom shell
is still being developed and does not yet include a panel or application dock.

## Tests

```sh
PYTHONPATH=src python -m unittest discover -s tests
```
