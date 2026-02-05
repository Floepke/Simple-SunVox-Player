import json
import os
import platform
import sys
from ctypes import CDLL, c_char_p, c_int32, c_uint32

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter import font as tkfont


class SunVoxPlayer:
    def __init__(self) -> None:
        self._lib = None
        self._slot = 0
        self._initialized = False
        self._paused = False
        self._current_file: str | None = None
        self._volume = 100

    def _detect_lib_path(self) -> str:
        base_dir = getattr(
            sys, "_MEIPASS", os.path.dirname(os.path.realpath(__file__))
        )
        arch = platform.machine().lower()
        if arch in {"aarch64", "arm64"}:
            lib_folder = "lib_arm64"
        elif arch.startswith("arm"):
            lib_folder = "lib_arm"
        elif arch in {"i386", "i686"}:
            lib_folder = "lib_x86"
        else:
            lib_folder = "lib_x86_64"
        return os.path.join(
            base_dir,
            "sunvox_lib",
            "sunvox_lib",
            "linux",
            lib_folder,
            "sunvox.so",
        )

    def _bind(self) -> None:
        self._lib.sv_init.restype = c_int32
        self._lib.sv_init.argtypes = [c_char_p, c_int32, c_int32, c_uint32]
        self._lib.sv_deinit.restype = c_int32
        self._lib.sv_deinit.argtypes = []
        self._lib.sv_open_slot.restype = c_int32
        self._lib.sv_open_slot.argtypes = [c_int32]
        self._lib.sv_close_slot.restype = c_int32
        self._lib.sv_close_slot.argtypes = [c_int32]
        self._lib.sv_load.restype = c_int32
        self._lib.sv_load.argtypes = [c_int32, c_char_p]
        self._lib.sv_play_from_beginning.restype = c_int32
        self._lib.sv_play_from_beginning.argtypes = [c_int32]
        self._lib.sv_rewind.restype = c_int32
        self._lib.sv_rewind.argtypes = [c_int32, c_int32]
        self._lib.sv_get_current_line.restype = c_int32
        self._lib.sv_get_current_line.argtypes = [c_int32]
        self._lib.sv_get_song_length_lines.restype = c_uint32
        self._lib.sv_get_song_length_lines.argtypes = [c_int32]
        self._lib.sv_pause.restype = c_int32
        self._lib.sv_pause.argtypes = [c_int32]
        self._lib.sv_resume.restype = c_int32
        self._lib.sv_resume.argtypes = [c_int32]
        self._lib.sv_stop.restype = c_int32
        self._lib.sv_stop.argtypes = [c_int32]
        self._lib.sv_volume.restype = c_int32
        self._lib.sv_volume.argtypes = [c_int32, c_int32]

    def init(self) -> None:
        lib_path = self._detect_lib_path()
        if not os.path.exists(lib_path):
            raise FileNotFoundError(
                f"SunVox shared library not found: {lib_path}"
            )
        self._lib = CDLL(lib_path)
        self._bind()

        version = self._lib.sv_init(None, 44100, 2, 0)
        if version < 0:
            raise RuntimeError(f"sv_init failed with error code {version}")

        open_result = self._lib.sv_open_slot(self._slot)
        if open_result != 0:
            raise RuntimeError(
                f"sv_open_slot failed with error code {open_result}"
            )

        self._initialized = True

    def load_and_play(self, file_path: str) -> None:
        if not self._initialized:
            return
        self.stop()

        result = self._lib.sv_load(self._slot, file_path.encode("utf-8"))
        if result != 0:
            raise RuntimeError(f"sv_load failed with error code {result}")

        self._lib.sv_volume(self._slot, self._volume)
        result = self._lib.sv_play_from_beginning(self._slot)
        if result != 0:
            raise RuntimeError(
                f"sv_play_from_beginning failed with error code {result}"
            )
        self._paused = False
        self._current_file = file_path

    def get_song_length_lines(self) -> int:
        if not self._initialized:
            return 0
        return int(self._lib.sv_get_song_length_lines(self._slot))

    def get_current_line(self) -> int:
        if not self._initialized:
            return 0
        return int(self._lib.sv_get_current_line(self._slot))

    def rewind(self, line: int) -> None:
        if not self._initialized:
            return
        self._lib.sv_rewind(self._slot, int(line))

    def current_file(self) -> str | None:
        return self._current_file

    def has_current_file(self) -> bool:
        return self._current_file is not None

    def is_paused(self) -> bool:
        return self._paused

    def set_volume(self, volume: int) -> None:
        self._volume = max(0, min(256, volume))
        if self._initialized:
            self._lib.sv_volume(self._slot, self._volume)

    def volume(self) -> int:
        return self._volume

    def pause(self) -> None:
        if not self._initialized:
            return
        result = self._lib.sv_pause(self._slot)
        if result == 0:
            self._paused = True

    def pause_ok(self) -> bool:
        if not self._initialized:
            return False
        result = self._lib.sv_pause(self._slot)
        if result == 0:
            self._paused = True
            return True
        return False

    def resume(self) -> None:
        if not self._initialized:
            return
        result = self._lib.sv_resume(self._slot)
        if result == 0:
            self._paused = False

    def resume_ok(self) -> bool:
        if not self._initialized:
            return False
        result = self._lib.sv_resume(self._slot)
        if result == 0:
            self._paused = False
            return True
        return False

    def toggle_pause(self) -> None:
        if self._paused:
            if not self.resume_ok():
                self.stop()
        else:
            if not self.pause_ok():
                self.stop()

    def stop(self) -> None:
        if self._initialized:
            self._lib.sv_stop(self._slot)
            self._paused = False
            self._current_file = None

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self.stop()
        self._lib.sv_close_slot(self._slot)
        self._lib.sv_deinit()
        self._initialized = False
        self._current_file = None

class SunVoxBrowserApp(ctk.CTk):
    def __init__(self, player: SunVoxPlayer) -> None:
        super().__init__()
        self._player = player
        self.title("Simple SunVox Music Player")
        self.geometry("1024x1024")

        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("dark-blue")

        self._settings_path = os.path.join(
            os.path.expanduser("~"), ".sunvox_player.json"
        )
        self._allowed_ext = (".sunvox", ".svx", ".xm", ".mod")
        self._item_info: dict[str, dict[str, object]] = {}
        self._seeking = False

        self._bg = "#1e1f22"
        self._fg = "#d7dae0"
        self._bg_panel = "#2b2d31"
        self._accent = "#3b82f6"
        self.configure(fg_color=self._bg)

        self._init_tree_style()

        self._current_path = self._load_last_path()
        if not os.path.isdir(self._current_path):
            self._current_path = "/"

        self.tree_frame = ctk.CTkFrame(self, fg_color=self._bg_panel)
        self._tree = ttk.Treeview(
            self.tree_frame, columns=("size",), show="tree headings", selectmode="browse"
        )
        self._tree.heading("#0", text="Name", anchor="w")
        self._tree.heading("size", text="Size", anchor="e")
        self._tree.column("#0", anchor="w", stretch=True)
        self._tree.column("size", anchor="e", width=120, stretch=False)
        self._tree.tag_configure("folder", foreground="#b0b5bd")
        self._tree.tag_configure("file", foreground="#4ade80")
        self._tree.tag_configure("up", foreground="#b0b5bd")
        self._tree.bind("<ButtonRelease-1>", self._on_click)
        self.tree_scroll = ttk.Scrollbar(self.tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=self.tree_scroll.set)

        self.control_frame = ctk.CTkFrame(self, fg_color=self._bg_panel)
        self._volume_var = tk.DoubleVar(value=self._player.volume())
        self._volume_slider = ctk.CTkSlider(
            self.control_frame,
            from_=0,
            to=256,
            variable=self._volume_var,
            command=self._on_volume_changed,
            height=20,
            orientation="horizontal",
        )
        self._volume_label = ctk.CTkLabel(self.control_frame, text="Master volume")

        self._seek_var = tk.DoubleVar(value=0)
        self._seek_slider = ctk.CTkSlider(
            self.control_frame,
            from_=0,
            to=1,
            variable=self._seek_var,
            height=20,
            orientation="horizontal",
        )
        self._seek_label = ctk.CTkLabel(self.control_frame, text="Playhead position")
        self._seek_slider.bind("<ButtonPress-1>", self._on_seek_pressed)
        self._seek_slider.bind("<ButtonRelease-1>", self._on_seek_released)

        
        self._volume_label.pack(in_=self.control_frame, side="top", anchor="w", padx=12, pady=(10, 2))
        self._volume_slider.pack(in_=self.control_frame, side="top", fill="x", padx=12, pady=(0, 8))
        self._seek_label.pack(in_=self.control_frame, side="top", anchor="w", padx=12, pady=(0, 2))
        self._seek_slider.pack(in_=self.control_frame, side="top", fill="x", padx=12, pady=(0, 12))

        self.tree_frame.pack(fill="both", expand=True, padx=10, pady=(10, 6))
        self.control_frame.pack(fill="x", padx=10, pady=(5, 10))

        self.tree_scroll.pack(side="right", fill="y", padx=(0, 6), pady=6)
        self._tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)

        self.bind("<space>", self._on_space)
        self.bind("<Return>", self._on_enter)
        self.bind("<KP_Enter>", self._on_enter)
        self.bind("<BackSpace>", self._on_backspace)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Up>", self._on_arrow_up)
        self.bind("<Down>", self._on_arrow_down)
        self.bind("<FocusIn>", self._on_app_focus)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._populate()
        self._schedule_seek_update()
        self._tree.focus_set()

    def _on_app_focus(self, _event) -> None:
        self._tree.focus_set()

    def _on_arrow_up(self, _event) -> None:
        self._move_selection(-1)

    def _on_arrow_down(self, _event) -> None:
        self._move_selection(1)

    def _move_selection(self, delta: int) -> None:
        items = self._tree.get_children()
        if not items:
            return
        selected = self._tree.selection()
        if selected:
            current = selected[0]
            try:
                idx = items.index(current)
            except ValueError:
                idx = 0
        else:
            idx = 0

        new_idx = max(0, min(len(items) - 1, idx + delta))
        target = items[new_idx]
        self._tree.selection_set(target)
        self._tree.see(target)
        self._tree.focus_set()

    def _init_tree_style(self) -> None:
        families = set(tkfont.families())
        if "C059" in families:
            tree_family = "C059"
        else:
            tree_family = tkfont.nametofont("TkDefaultFont").actual("family")

        self._tree_font = tkfont.Font(family=tree_family, size=12)
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Treeview",
            font=self._tree_font,
            rowheight=34,
            background=self._bg_panel,
            fieldbackground=self._bg_panel,
            foreground=self._fg,
            bordercolor=self._bg_panel,
            lightcolor=self._bg_panel,
            darkcolor=self._bg_panel,
        )
        style.map(
            "Treeview",
            background=[("selected", self._accent)],
            foreground=[("selected", "#000000")],
        )
        style.configure(
            "Treeview.Heading",
            font=self._tree_font,
            background=self._bg_panel,
            foreground=self._fg,
        )
        style.map(
            "Treeview.Heading",
            background=[("active", self._bg_panel), ("pressed", self._bg_panel)],
            foreground=[("active", self._fg), ("pressed", self._fg)],
        )

        style.configure(
            "TScrollbar",
            background=self._bg_panel,
            troughcolor=self._bg,
            bordercolor=self._bg,
            lightcolor=self._bg_panel,
            darkcolor=self._bg_panel,
            arrowcolor=self._fg,
        )
        style.map(
            "TScrollbar",
            background=[("active", self._bg_panel)],
            arrowcolor=[("active", self._fg)],
        )

        style.configure(
            "Horizontal.TScale",
            background=self._bg,
            troughcolor=self._bg_panel,
        )

        style.configure(
            "Vertical.TScale",
            background=self._bg,
            troughcolor=self._bg_panel,
        )
        style.map(
            "Horizontal.TScale",
            background=[("active", self._bg)],
        )

    def _load_last_path(self) -> str:
        try:
            with open(self._settings_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
                return str(data.get("last_path", "/"))
        except (OSError, json.JSONDecodeError):
            return "/"

    def _save_last_path(self) -> None:
        try:
            with open(self._settings_path, "w", encoding="utf-8") as handle:
                json.dump({"last_path": self._current_path}, handle)
        except OSError:
            pass

    def _populate(self) -> None:
        self._tree.delete(*self._tree.get_children())
        self._item_info.clear()

        if os.path.dirname(self._current_path) != self._current_path:
            item = self._tree.insert("", "end", text="..", values=("",), tags=("up",))
            self._item_info[item] = {
                "path": os.path.dirname(self._current_path),
                "is_dir": True,
                "is_up": True,
            }

        try:
            entries = os.listdir(self._current_path)
        except OSError:
            if self._current_path != "/":
                self._current_path = "/"
                try:
                    entries = os.listdir(self._current_path)
                except OSError:
                    entries = []
            else:
                entries = []

        dirs: list[str] = []
        files: list[str] = []
        for name in entries:
            full_path = os.path.join(self._current_path, name)
            if os.path.isdir(full_path):
                dirs.append(name)
            elif name.lower().endswith(self._allowed_ext):
                files.append(name)

        for name in sorted(dirs, key=str.lower):
            full_path = os.path.join(self._current_path, name)
            item = self._tree.insert(
                "", "end", text=name, values=("",), tags=("folder",)
            )
            self._item_info[item] = {
                "path": full_path,
                "is_dir": True,
                "is_up": False,
            }

        for name in sorted(files, key=str.lower):
            full_path = os.path.join(self._current_path, name)
            size_bytes = 0
            try:
                size_bytes = os.path.getsize(full_path)
            except OSError:
                size_bytes = 0
            size_kb = max(1, (size_bytes + 1023) // 1024) if size_bytes else 0
            size_text = f"{size_kb} KB" if size_kb else ""
            item = self._tree.insert(
                "",
                "end",
                text=f"𝅘𝅥𝅮 {name}",
                values=(size_text,),
                tags=("file",),
            )
            self._item_info[item] = {
                "path": full_path,
                "is_dir": False,
                "is_up": False,
            }

        self._tree.focus_set()

    def _activate_item(self, item_id: str) -> None:
        info = self._item_info.get(item_id)
        if not info:
            return
        if info.get("is_dir"):
            self._current_path = str(info.get("path", "/"))
            self._populate()
            self._tree.focus_set()
            return
        path = str(info.get("path", ""))
        if not path:
            return
        if self._player.current_file() == path:
            self._player.toggle_pause()
            return
        self._try_play_path(path)

    def _try_play_path(self, path: str) -> None:
        try:
            self._player.load_and_play(path)
            self._update_seek_range()
            self._refresh_seek_slider()
            return
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Playback Error", str(exc))

    def _toggle_for_selected(self) -> None:
        selected = self._tree.selection()
        if not selected:
            return
        info = self._item_info.get(selected[0])
        if not info or info.get("is_dir"):
            return
        self._activate_item(selected[0])

    def _on_click(self, event) -> None:
        item = self._tree.identify_row(event.y)
        if not item:
            return
        self._tree.selection_set(item)
        self._activate_item(item)

    def _on_space(self, _event) -> None:
        self._toggle_for_selected()

    def _on_enter(self, _event) -> None:
        selected = self._tree.selection()
        if not selected:
            return
        self._activate_item(selected[0])
        self._tree.focus_set()

    def _on_backspace(self, _event) -> None:
        parent = os.path.dirname(self._current_path)
        if parent and parent != self._current_path:
            self._current_path = parent
            self._populate()
            self._tree.focus_set()

    def _on_volume_changed(self, value: str) -> None:
        try:
            vol = int(float(value))
        except ValueError:
            return
        self._player.set_volume(vol)

    def _update_seek_range(self) -> None:
        length = self._player.get_song_length_lines()
        self._seek_slider.configure(to=max(0, length))

    def _refresh_seek_slider(self) -> None:
        if self._seeking:
            return
        if not self._player.has_current_file():
            self._seek_var.set(0)
            return
        self._seek_var.set(self._player.get_current_line())

    def _on_seek_pressed(self, _event) -> None:
        self._seeking = True

    def _on_seek_released(self, _event) -> None:
        self._seeking = False
        target = int(round(self._seek_var.get()))
        self._player.rewind(target)

    def _schedule_seek_update(self) -> None:
        self._refresh_seek_slider()
        self.after(200, self._schedule_seek_update)

    def _on_close(self) -> None:
        self._save_last_path()
        self._player.shutdown()
        self.destroy()


def main() -> int:
    player = SunVoxPlayer()
    try:
        player.init()
    except Exception as exc:  # noqa: BLE001
        messagebox.showerror("SunVox Init Error", str(exc))
        return 1

    app = SunVoxBrowserApp(player)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
