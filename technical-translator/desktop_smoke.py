"""Exercise the Tk file-drop binding and complete a portable PDF job through the UI."""

import sys


def drop_pdf(app, path):
    widget = str(app.listbox)
    namespace = "::tkdnd::generic"
    assert app.tk.call("bind", widget, "<<DropTargetTypes>>")
    for key, value in (("_drag_source", widget), ("_drop_target", widget),
                       ("_common_drag_source_types", "DND_Files"), ("_common_drop_target_types", "DND_Files"),
                       ("_typelist", "DND_Files"), ("_types", "DND_Files"), ("_action", "copy"),
                       ("_actionlist", "copy"), ("_codelist", "")):
        app.tk.call("set", f"{namespace}::{key}", value)
    name = path.as_posix()
    for data in (name, (name, name)):
        app.tk.call(f"{namespace}::SetDroppedData", data)
        assert app.tk.call(f"{namespace}::HandleDrop", widget, widget, "", 20, 20, 0) == "copy"
        assert app.files == [path] and app.selected() == path
        assert "Pominięte" not in app.notice.get()


def translate_pdf(app, path):
    updates = []
    errors = []
    started = False

    def observe(*_):
        title = app.activity.get()
        sample = (title, app.percent.get(), bool(app.active and app.live), bool(app.preview))
        if sample not in updates:
            updates.append(sample)

    def stop_on_error(_kind, error, _trace):
        errors.append(str(error))
        app.quit()

    def check():
        nonlocal started
        if not started and app.model.get():
            assert app.model.get() == "translategemma:4b"
            app.start_button.invoke()
            started = True
            assert app.active == path
        elif started and app.active is None:
            app.quit()
            return
        app.after(40, check)

    app.report_callback_exception = stop_on_error
    try:
        app.update()
        drop_pdf(app, path)
        app.activity.trace_add("write", observe)
        app.after(0, check)
        app.after(180_000, app.quit)
        app.mainloop()
        assert not errors, errors
        result = app.results.get(path)
        assert result, app.detail.get()
        assert any("Odczyt" in title for title, _, _, _ in updates), updates
        assert any("OCR" in title for title, _, _, _ in updates), updates
        assert any("w toku" in title and percent == "0%" and preview for title, percent, _, preview in updates), updates
        assert any("w toku" in title and partial and percent not in ("", "0%", "100%")
                   for title, percent, partial, _ in updates), updates
        assert app.percent.get() == "100%" and app.activity.get().startswith("Tłumaczenie gotowe")
        assert app.export_button.instate(["!disabled"])
        assert "pomp" in app.translation.get("1.0", "end-1c").casefold()
        if sys.platform == "win32":
            from PIL import ImageGrab

            app.update_idletasks()
            try:
                ImageGrab.grab(window=int(app.wm_frame(), 0)).save(path.with_name("ui-preview.png"))
            except OSError:
                pass  # The runner may expose a window without a capturable desktop.
        return result, {"file_drop": True, "states": updates, "completion": app.activity.get()}
    finally:
        app.destroy()
