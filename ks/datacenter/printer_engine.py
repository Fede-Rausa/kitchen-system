"""Receipt and voucher JSON template engine with conditional Windows printing (win32ui)."""

from datetime import datetime
import json
from pathlib import Path
import re
from ks.datacenter.ks_general_settings import is_printing_available

SUPPORTED_BOX_TYPES = (
    "textBox",
    "draw_with_text_ASCII",
    "order id",
    "prodBox",
    "base price",
    "total price",
    "total discount",
    "noteBox",
    "timestamp",
    "customer_name",
    "table_id",
    "payment_method",
    "menuBox",
    "voucherBox",
)

_SAFE_TPL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$")


def default_receipt_template() -> dict:
    """Return the default receipt template structure. In: none. Out: template dict."""
    return {
        "b1": {
            "boxType": "textBox",
            "fontfamily": "Arial",
            "fontsize": 28,
            "fontweight": 700,
            "leftspace": 40,
            "topspace": 20,
            "linespace": 30,
            "text": "=== KITCHEN SYSTEM ===",
        },
        "b2": {
            "boxType": "order id",
            "fontfamily": "Arial",
            "fontsize": 20,
            "fontweight": 700,
            "leftspace": 40,
            "topspace": 25,
            "prev": "Ordine #",
            "post": "",
        },
        "b3": {
            "boxType": "timestamp",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "",
            "post": "",
        },
        "b4": {
            "boxType": "customer_name",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "Cliente: ",
            "post": "",
        },
        "b5": {
            "boxType": "table_id",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "Tavolo: ",
            "post": "",
        },
        "b6": {
            "boxType": "prodBox",
            "fontfamily": "Arial",
            "fontsize": 18,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 25,
            "linespace": 24,
            "prev": "",
            "in0": " x",
            "in1": "  ",
            "post": "",
        },
        "b7": {
            "boxType": "menuBox",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 20,
            "linespace": 22,
            "prev": "Menu: ",
            "post": "",
        },
        "b8": {
            "boxType": "voucherBox",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 20,
            "linespace": 22,
            "prev": "Voucher: ",
            "post": "",
        },
        "b9": {
            "boxType": "base price",
            "fontfamily": "Arial",
            "fontsize": 18,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 25,
            "prev": "Subtotale: ",
            "post": "",
        },
        "b10": {
            "boxType": "total discount",
            "fontfamily": "Arial",
            "fontsize": 18,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "Sconti: -",
            "post": "",
        },
        "b11": {
            "boxType": "total price",
            "fontfamily": "Arial",
            "fontsize": 22,
            "fontweight": 700,
            "leftspace": 40,
            "topspace": 25,
            "prev": "TOTALE: ",
            "post": "",
        },
        "b12": {
            "boxType": "payment_method",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "Pagamento: ",
            "post": "",
        },
        "b13": {
            "boxType": "noteBox",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "linespace": 22,
            "prev": "Note: ",
            "post": "",
        },
    }


def default_voucher_template() -> dict:
    """Return the default voucher template structure. In: none. Out: template dict."""
    return {
        "v1": {
            "boxType": "textBox",
            "fontfamily": "Arial",
            "fontsize": 26,
            "fontweight": 700,
            "leftspace": 40,
            "topspace": 25,
            "linespace": 30,
            "text": "*** BUONO VOUCHER ***",
        },
        "v2": {
            "boxType": "voucherBox",
            "fontfamily": "Arial",
            "fontsize": 20,
            "fontweight": 700,
            "leftspace": 40,
            "topspace": 25,
            "linespace": 26,
            "prev": "",
            "post": "",
        },
        "v3": {
            "boxType": "order id",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "Ordine #",
            "post": "",
        },
        "v4": {
            "boxType": "timestamp",
            "fontfamily": "Arial",
            "fontsize": 16,
            "fontweight": 400,
            "leftspace": 40,
            "topspace": 22,
            "prev": "",
            "post": "",
        },
    }


def ensure_default_templates(project_dir: Path | str) -> None:
    """Create default receipt and voucher JSON templates if the folders are empty. In: project_dir (Path|str). Out: None."""
    root = Path(project_dir)
    rec_dir = root / "json" / "receipts_templates"
    vou_dir = root / "json" / "voucher_templates"
    rec_dir.mkdir(parents=True, exist_ok=True)
    vou_dir.mkdir(parents=True, exist_ok=True)

    rec_default = rec_dir / "default_receipt.json"
    if not any(rec_dir.glob("*.json")):
        rec_default.write_text(json.dumps(default_receipt_template(), indent=2, ensure_ascii=False), encoding="utf-8")

    vou_default = vou_dir / "default_voucher.json"
    if not any(vou_dir.glob("*.json")):
        vou_default.write_text(json.dumps(default_voucher_template(), indent=2, ensure_ascii=False), encoding="utf-8")


def safe_resolve_template_path(folder: Path | str, filename: str) -> Path:
    """Safely resolve a template filename inside folder, blocking path traversal. In: folder (Path|str), filename (str). Out: Path."""
    clean = Path(str(filename).strip()).name
    if not clean or clean in {".", ".."} or not _SAFE_TPL_NAME_RE.match(clean):
        raise ValueError(f"Invalid template filename: '{filename}'")
    if not clean.lower().endswith(".json"):
        clean = f"{clean}.json"
    base = Path(folder).resolve()
    target = (base / clean).resolve()
    if target.parent != base:
        raise ValueError(f"Template path escapes target directory: '{filename}'")
    return target


def validate_template(data: object) -> dict:
    """Validate that a parsed JSON object is a valid printer template dict. In: data (object). Out: validated dict."""
    if not isinstance(data, dict) or not data:
        raise ValueError("Template must be a non-empty JSON object of blocks.")
    for block_id, block in data.items():
        if not isinstance(block, dict):
            raise ValueError(f"Block '{block_id}' must be an object.")
        btype = block.get("boxType")
        if btype not in SUPPORTED_BOX_TYPES:
            raise ValueError(f"Unsupported boxType '{btype}' in block '{block_id}'.")
        for num_key in ("fontsize", "fontweight", "leftspace", "topspace", "linespace"):
            if num_key in block and block[num_key] is not None:
                if int(block[num_key]) < 0:
                    raise ValueError(f"{block_id}.{num_key} must be >= 0.")
    return data


def load_template(path: Path | str) -> dict:
    """Load and validate a JSON printer template from disk. In: path (Path|str). Out: validated template dict."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Template not found: {p.name}")
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unreadable template '{p.name}': {exc}") from exc
    return validate_template(raw)


def save_template(path: Path | str, data: dict, overwrite: bool = True) -> Path:
    """Validate and save a JSON printer template to disk. In: path (Path|str), data (dict), overwrite (bool). Out: saved Path."""
    validated = validate_template(data)
    p = Path(path)
    if not overwrite and p.exists():
        raise FileExistsError(f"Template '{p.name}' already exists.")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(validated, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def render_template_commands(template_data: dict, ctx: dict) -> list[dict]:
    """Render a template + order context into printable draw commands. In: template_data (dict), ctx (dict). Out: list[dict]."""
    validate_template(template_data)
    currency = ctx.get("currency", "€")
    commands: list[dict] = []

    for block in template_data.values():
        btype = block["boxType"]
        fontfamily = str(block.get("fontfamily", "Arial"))
        fontsize = int(block.get("fontsize", 18))
        fontweight = 400 if btype == "draw_with_text_ASCII" else int(block.get("fontweight", 400))
        left = int(block.get("leftspace", 40))
        top = int(block.get("topspace", 20))
        linespace = int(block.get("linespace", max(20, fontsize + 4)))
        prev = str(block.get("prev", ""))
        post = str(block.get("post", ""))

        lines: list[str] = []
        if btype in ("textBox", "draw_with_text_ASCII"):
            lines = str(block.get("text", "")).split("\n")
        elif btype == "order id":
            lines = [f"{prev}{str(ctx.get('invoice_id', 0)).zfill(3)}{post}"]
        elif btype == "timestamp":
            ts = ctx.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            lines = [f"{prev}{ts}{post}"]
        elif btype == "base price":
            lines = [f"{prev}{currency} {float(ctx.get('base_price', 0.0)):.2f}{post}"]
        elif btype == "total discount":
            lines = [f"{prev}{currency} {float(ctx.get('total_discounts', 0.0)):.2f}{post}"]
        elif btype == "total price":
            lines = [f"{prev}{currency} {float(ctx.get('final_price', 0.0)):.2f}{post}"]
        elif btype == "customer_name":
            val = str(ctx.get("customer_name") or "").strip()
            if val:
                lines = [f"{prev}{val}{post}"]
        elif btype == "table_id":
            val = str(ctx.get("table_id") or "").strip()
            if val:
                lines = [f"{prev}{val}{post}"]
        elif btype == "payment_method":
            val = str(ctx.get("payment_method") or "").strip()
            if val:
                lines = [f"{prev}{val}{post}"]
        elif btype == "noteBox":
            note_val = str(ctx.get("notes") or "").strip()
            if note_val:
                lines = f"{prev}{note_val}{post}".split("\n")
        elif btype == "prodBox":
            in0 = str(block.get("in0", " x"))
            in1 = str(block.get("in1", f" {currency} "))
            for item in ctx.get("products", []):
                line_total = float(item["unit_price"]) * int(item["qty"])
                lines.append(f"{prev}{item['name']}{in0}{item['qty']}{in1}{line_total:.2f}{post}")
        elif btype == "menuBox":
            for item in ctx.get("menus", []):
                disc = float(item["unit_discount"]) * int(item["qty"])
                lines.append(f"{prev}{item['name']} x{item['qty']} (-{currency} {disc:.2f}){post}")
        elif btype == "voucherBox":
            for item in ctx.get("vouchers", []):
                lines.append(f"{prev}{item['name']} x{item['qty']} ({currency} {float(item['amount']):.2f}){post}")

        if lines:
            commands.append(
                {
                    "boxType": btype,
                    "fontfamily": fontfamily,
                    "fontsize": fontsize,
                    "fontweight": fontweight,
                    "leftspace": left,
                    "topspace": top,
                    "linespace": linespace,
                    "lines": lines,
                }
            )
    return commands


def _send_commands_windows(printer_name: str, commands: list[dict], doc_name: str) -> None:
    """Send rendered print commands to a Windows GDI printer via win32print/win32ui. In: printer_name (str), commands (list[dict]), doc_name (str). Out: None."""
    import win32print
    import win32ui

    printers = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL)]
    if printer_name not in printers:
        raise RuntimeError(f"Printer '{printer_name}' not found.")

    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(printer_name)
    dc.StartDoc(doc_name)
    dc.StartPage()
    try:
        y = 0
        for cmd in commands:
            font = win32ui.CreateFont(
                {
                    "name": cmd["fontfamily"],
                    "height": cmd["fontsize"],
                    "weight": cmd["fontweight"],
                }
            )
            dc.SelectObject(font)
            y += cmd["topspace"]
            gap = cmd["linespace"]
            if cmd["boxType"] == "draw_with_text_ASCII":
                metrics = dc.GetTextMetrics()
                gap = int(metrics["tmHeight"]) + int(metrics["tmExternalLeading"])
            for line in cmd["lines"]:
                y += gap
                dc.TextOut(cmd["leftspace"], y, line)
    finally:
        dc.EndPage()
        dc.EndDoc()
        dc.DeleteDC()


def print_template_document(
    printer_name: str | None,
    template_data: dict,
    ctx: dict,
    doc_name: str = "Kitchen System",
    printer_fn=None,
) -> bool:
    """Render and print one document if a printer and Windows GDI backend are available. In: printer_name (str|None), template_data (dict), ctx (dict), doc_name (str), printer_fn (callable|None). Out: True if printed, False if skipped."""
    if not printer_name:
        return False
    sender = printer_fn if printer_fn is not None else (_send_commands_windows if is_printing_available() else None)
    if sender is None:
        return False
    commands = render_template_commands(template_data, ctx)
    sender(printer_name, commands, doc_name)
    return True


def print_order_documents(
    project_dir: Path | str,
    printer_name: str | None,
    receipt_copies: int,
    order_ctx: dict,
    purchased_vouchers: list[dict] | None = None,
    printer_fn=None,
    receipt_template: str = "default_receipt.json",
) -> dict:
    """Print receipt_copies of the selected receipt template (with fallback to default_receipt.json) and 1 copy per purchased voucher unit. In: project_dir, printer_name, receipt_copies, order_ctx, purchased_vouchers, printer_fn, receipt_template. Out: result dict."""
    if not printer_name or (printer_fn is None and not is_printing_available()):
        return {"printed_receipts": 0, "printed_vouchers": 0, "skipped": True, "warnings": [], "errors": []}

    root = Path(project_dir)
    ensure_default_templates(root)
    copies = max(1, int(receipt_copies or 1))
    printed_receipts = 0
    printed_vouchers = 0
    warnings: list[str] = []
    errors: list[str] = []

    rec_dir = root / "json" / "receipts_templates"
    chosen_name = str(receipt_template or "default_receipt.json").strip() or "default_receipt.json"
    rec_tpl = None
    try:
        rec_path = safe_resolve_template_path(rec_dir, chosen_name)
        rec_tpl = load_template(rec_path)
    except Exception as exc:
        if chosen_name != "default_receipt.json":
            fallback_path = rec_dir / "default_receipt.json"
            try:
                rec_tpl = load_template(fallback_path)
                warnings.append(f"Receipt template '{chosen_name}' unavailable ({exc}); used 'default_receipt.json'.")
            except Exception as fb_exc:
                errors.append(f"{chosen_name}: {exc}; fallback failed: {fb_exc}")
        else:
            errors.append(str(exc))

    if rec_tpl is not None:
        try:
            for idx in range(copies):
                print_template_document(
                    printer_name,
                    rec_tpl,
                    order_ctx,
                    doc_name=f"Receipt #{order_ctx.get('invoice_id', 0)} ({idx + 1}/{copies})",
                    printer_fn=printer_fn,
                )
                printed_receipts += 1
        except Exception as exc:
            errors.append(str(exc))

    for v_item in purchased_vouchers or []:
        qty = int(v_item.get("qty", 0))
        if qty <= 0:
            continue
        tpl_name = str(v_item.get("printer_template") or "default_voucher.json")
        v_ctx = {
            **order_ctx,
            "vouchers": [
                {
                    "name": v_item["name"],
                    "qty": 1,
                    "amount": float(v_item["unit_price"]),
                }
            ],
        }
        try:
            tpl_path = safe_resolve_template_path(root / "json" / "voucher_templates", tpl_name)
            if not tpl_path.exists():
                tpl_path = root / "json" / "voucher_templates" / "default_voucher.json"
            v_tpl = load_template(tpl_path)
            for idx in range(qty):
                print_template_document(
                    printer_name,
                    v_tpl,
                    v_ctx,
                    doc_name=f"Voucher {v_item['name']} ({idx + 1}/{qty})",
                    printer_fn=printer_fn,
                )
                printed_vouchers += 1
        except Exception as exc:
            errors.append(f"{v_item['name']}: {exc}")

    return {
        "printed_receipts": printed_receipts,
        "printed_vouchers": printed_vouchers,
        "skipped": False,
        "warnings": warnings,
        "errors": errors,
    }
