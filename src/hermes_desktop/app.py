import json
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk

from .agent import AgentError, AgentResponse, HermesAgent
from .skills import (
    SKILLS,
    SkillError,
    get_skill,
    parse_arguments,
    run_skill,
    workspace_root,
)


class HermesDesktop(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="io.hermes.desktop")
        self.agent = HermesAgent()
        self.messages: list[dict] = []
        self.request_in_flight = False
        self.window: Gtk.ApplicationWindow | None = None
        self.transcript: Gtk.TextView | None = None
        self.prompt: Gtk.Entry | None = None
        self.send_button: Gtk.Button | None = None
        self.status: Gtk.Label | None = None

    def do_activate(self):
        if self.window is not None:
            self.window.present()
            return
        self.window = Gtk.ApplicationWindow(application=self, title="Hermes Desktop")
        self.window.set_default_size(1100, 760)
        self.window.add_css_class("hermes-window")

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.append(self._header())
        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        content.append(self._sidebar())
        content.append(self._main_content())
        root.append(content)
        self.window.set_child(root)
        self._install_css()
        self.window.present()

    def _header(self) -> Gtk.Widget:
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        header.add_css_class("header")
        title = Gtk.Label(label="HERMES")
        title.add_css_class("brand")
        subtitle = Gtk.Label(label="Your desktop, your agent")
        subtitle.add_css_class("muted")
        header.append(title)
        header.append(subtitle)
        return header

    def _sidebar(self) -> Gtk.Widget:
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sidebar.set_size_request(230, -1)
        sidebar.add_css_class("sidebar")
        sidebar.append(self._section_label("WORKSPACE"))
        workspace = Gtk.Label(label=str(workspace_root()))
        workspace.set_xalign(0)
        workspace.set_wrap(True)
        workspace.add_css_class("muted")
        sidebar.append(workspace)
        sidebar.append(self._section_label("BUILT IN"))
        sidebar.append(Gtk.Label(label="Hermes chat\nLocal skills"))
        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        sidebar.append(spacer)
        sidebar.append(self._section_label("STATUS"))
        self.status = Gtk.Label(label="Ready")
        self.status.set_xalign(0)
        self.status.add_css_class("muted")
        sidebar.append(self.status)
        return sidebar

    def _main_content(self) -> Gtk.Widget:
        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        main.set_hexpand(True)
        main.set_vexpand(True)
        main.set_margin_top(32)
        main.set_margin_bottom(32)
        main.set_margin_start(36)
        main.set_margin_end(36)

        heading = Gtk.Label(label="Welcome to Hermes")
        heading.set_xalign(0)
        heading.add_css_class("heading")
        main.append(heading)
        intro = Gtk.Label(
            label="A fresh foundation for your personal Wayland desktop."
        )
        intro.set_xalign(0)
        intro.add_css_class("muted")
        main.append(intro)

        cards = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        cards.append(self._info_card("Agent", "Chat with your configured local or remote model."))
        cards.append(self._info_card(
            "Skills",
            f"{len(SKILLS)} local tools; command execution requires your approval.",
        ))
        main.append(cards)

        section = Gtk.Label(label="Talk to Hermes")
        section.set_xalign(0)
        section.add_css_class("section-heading")
        main.append(section)
        self.transcript = Gtk.TextView()
        self.transcript.set_editable(False)
        self.transcript.set_cursor_visible(False)
        self.transcript.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.transcript.add_css_class("transcript")
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_child(self.transcript)
        main.append(scroll)

        composer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.prompt = Gtk.Entry()
        self.prompt.set_placeholder_text("Ask Hermes something...")
        self.prompt.set_hexpand(True)
        self.prompt.connect("activate", self._send_message)
        self.send_button = Gtk.Button(label="Send")
        self.send_button.add_css_class("suggested-action")
        self.send_button.connect("clicked", self._send_message)
        composer.append(self.prompt)
        composer.append(self.send_button)
        main.append(composer)

        skills_heading = Gtk.Label(label="Local skills")
        skills_heading.set_xalign(0)
        skills_heading.add_css_class("section-heading")
        main.append(skills_heading)
        skill_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        button = Gtk.Button(label="Run system overview")
        button.set_tooltip_text(SKILLS[0].description)
        button.connect("clicked", self._run_skill, SKILLS[0].name)
        skill_row.append(button)
        skill_row.append(Gtk.Label(label="Project tools are available to Hermes in chat."))
        main.append(skill_row)
        return main

    @staticmethod
    def _section_label(text: str) -> Gtk.Widget:
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.add_css_class("section-label")
        return label

    @staticmethod
    def _info_card(title: str, description: str) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.set_hexpand(True)
        card.add_css_class("card")
        title_label = Gtk.Label(label=title)
        title_label.set_xalign(0)
        title_label.add_css_class("section-heading")
        body = Gtk.Label(label=description)
        body.set_xalign(0)
        body.set_wrap(True)
        body.add_css_class("muted")
        card.append(title_label)
        card.append(body)
        return card

    def _send_message(self, *_args):
        if self.request_in_flight:
            return
        assert self.prompt is not None
        text = self.prompt.get_text().strip()
        if not text:
            return
        self.prompt.set_text("")
        self._append_message("You", text)
        self.messages.append({"role": "user", "content": text})
        self.request_in_flight = True
        self._set_busy(True)
        self._set_status("Thinking...")
        threading.Thread(target=self._request_reply, daemon=True).start()

    def _request_reply(self):
        try:
            reply = self.agent.reply(self.messages.copy())
            GLib.idle_add(self._handle_reply, reply, None)
        except AgentError as error:
            GLib.idle_add(self._handle_reply, None, str(error))

    def _handle_reply(self, reply: AgentResponse | None, error: str | None):
        if error:
            self._append_message("Hermes", error)
            self._set_status("Provider error")
            self.request_in_flight = False
            self._set_busy(False)
        elif reply and reply.tool_call:
            self.messages.append(reply.assistant_message)
            self._start_tool_call(reply.tool_call)
        elif reply and reply.text:
            self.messages.append(reply.assistant_message)
            self._append_message("Hermes", reply.text)
            self._set_status("Ready")
            self.request_in_flight = False
            self._set_busy(False)
        return GLib.SOURCE_REMOVE

    def _start_tool_call(self, tool_call: dict):
        try:
            function = tool_call["function"]
            skill = get_skill(function["name"])
            arguments = parse_arguments(function["arguments"])
        except (KeyError, TypeError, SkillError) as error:
            self._complete_tool(tool_call.get("id", ""), f"Tool request rejected: {error}")
            return

        if not skill.requires_approval:
            self._execute_tool(tool_call["id"], skill.name, arguments)
            return

        if skill.name == "run_workspace_command":
            detail = f"Arguments:\n{json.dumps(arguments.get('command'), ensure_ascii=False)}"
        else:
            detail = json.dumps(arguments, indent=2, ensure_ascii=False)
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f"Allow Hermes to run {skill.name}?",
        )
        dialog.format_secondary_text(
            f"Workspace: {workspace_root()}\n"
            "The process may access any path available to your account. "
            "Review carefully before allowing it.\n\n"
            f"{detail}"
        )
        dialog.connect("response", self._tool_confirmation_response, tool_call, skill.name, arguments)
        dialog.present()
        self._set_status("Waiting for your approval")

    def _tool_confirmation_response(self, dialog, response, tool_call, name, arguments):
        dialog.destroy()
        if response == Gtk.ResponseType.YES:
            self._execute_tool(tool_call["id"], name, arguments)
        else:
            self._complete_tool(tool_call["id"], "The user declined to run this command.")

    def _execute_tool(self, call_id: str, name: str, arguments: dict):
        self._set_status(f"Running {name}...")

        def execute():
            try:
                result = run_skill(name, arguments)
            except (SkillError, OSError) as error:
                result = f"Skill error: {error}"
            GLib.idle_add(self._complete_tool, call_id, result)

        threading.Thread(target=execute, daemon=True).start()

    def _complete_tool(self, call_id: str, result: str):
        self._append_message("Hermes skill result", result)
        self.messages.append(
            {"role": "tool", "tool_call_id": call_id, "content": result}
        )
        self._set_status("Thinking...")
        threading.Thread(target=self._request_reply, daemon=True).start()

    def _run_skill(self, _button, name: str):
        try:
            result = run_skill(name, {})
        except SkillError as error:
            result = f"Skill error: {error}"
        self._append_message(f"Skill: {name}", result)

    def _append_message(self, sender: str, text: str):
        assert self.transcript is not None
        buffer = self.transcript.get_buffer()
        end = buffer.get_end_iter()
        buffer.insert(end, f"{sender}\n{text}\n\n")
        self.transcript.scroll_to_iter(buffer.get_end_iter(), 0, False, 0, 0)

    def _set_status(self, text: str):
        assert self.status is not None
        self.status.set_text(text)

    def _set_busy(self, busy: bool):
        assert self.prompt is not None
        assert self.send_button is not None
        self.prompt.set_sensitive(not busy)
        self.send_button.set_sensitive(not busy)

    @staticmethod
    def _install_css():
        provider = Gtk.CssProvider()
        provider.load_from_data(
            b"""
            .hermes-window { background: #10131b; color: #eef0f7; }
            .header { padding: 18px 26px; background: #171b26; }
            .brand { font-size: 19px; font-weight: 800; letter-spacing: 2px; }
            .sidebar { padding: 26px 18px; background: #141823; }
            .section-label { color: #8992a8; font-size: 11px; font-weight: 700; }
            .nav-button { text-align: left; }
            .heading { font-size: 30px; font-weight: 700; }
            .section-heading { font-size: 17px; font-weight: 650; }
            .muted { color: #aab1c2; }
            .card { padding: 18px; border-radius: 12px; background: #1b2030; }
            .transcript { padding: 14px; background: #171b26; }
            """
        )
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )


def main():
    app = HermesDesktop()
    app.run(None)
