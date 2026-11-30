from __future__ import annotations
import json, tkinter as tk, urllib.error, urllib.request
from pathlib import Path
from framepulse_agent.config import config_file
from framepulse_agent.supabase import derive_neon_auth_url, extract_jwt_from_response

BG, CARD, INP, BRD, INK, MUT, FNT, ACC, ACT, DNG = "#121215", "#18181c", "#202026", "#2a2a30", "#f4f4f6", "#a1a1aa", "#71717a", "#34d399", "#091510", "#f87171"

def _save_credentials(email: str, password: str, cfg_path: Path | None = None) -> None:
    target = cfg_path or config_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    data["email"] = email.strip()
    data["password"] = password
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def _authenticate_neon(neon_url: str, auth_url: str, mode: str, email: str, password: str) -> str:
    base = derive_neon_auth_url(neon_url, auth_url)
    if not base: raise RuntimeError("Neon Auth URL is missing.")
    ep = f"{base}/sign-up/email" if mode == "register" else f"{base}/sign-in/email"
    body = {"email": email.strip(), "password": password, "name": email.strip().split("@")[0] or "Player"} if mode == "register" else {"email": email.strip(), "password": password}
    req = urllib.request.Request(ep, data=json.dumps(body).encode("utf-8"), method="POST", headers={"Content-Type": "application/json", "Accept": "application/json", "Origin": "http://localhost", "User-Agent": "FramePulseAgent/1.3.0"})
    try:
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
        with opener.open(req, timeout=15) as resp:
            raw = resp.read()
            hdr = resp.headers.get("set-auth-jwt")
            if hdr and hdr.strip().startswith("eyJ"): return hdr.strip()
            cand = extract_jwt_from_response(raw, resp.headers)
            if cand and cand.startswith("eyJ"): return cand
            if cand:
                treq = urllib.request.Request(f"{base}/token", headers={"Accept": "application/json", "Authorization": f"Bearer {cand}"})
                with opener.open(treq, timeout=15) as tres:
                    tok = extract_jwt_from_response(tres.read(), tres.headers)
                    if tok and tok.startswith("eyJ"): return tok
            raise RuntimeError("Server did not return a valid JWT.")
    except urllib.error.HTTPError as exc:
        msg = f"Sign-in failed (HTTP {exc.code})"
        try:
            err = json.loads(exc.read().decode("utf-8", errors="replace"))
            if isinstance(err, dict) and err.get("message"): msg = str(err["message"])
        except Exception: pass
        raise RuntimeError(msg) from exc

def open_account_dialog(*, neon_url: str, neon_auth_url: str = "", current_email: str = "", current_password: str = "", cfg_path: Path | None = None, on_saved=None) -> tuple[str, str] | None:
    res: list[tuple[str, str]] = []
    mode = {"v": "login"}
    r = tk.Tk()
    r.title("FramePulse — Account")
    r.configure(bg=BG)
    r.resizable(False, False)
    r.attributes("-topmost", True)
    r.geometry(f"400x430+{(r.winfo_screenwidth()-400)//2}+{(r.winfo_screenheight()-430)//2}")
    out = tk.Frame(r, bg=BG, padx=24, pady=22)
    out.pack(fill="both", expand=True)
    hdr = tk.Frame(out, bg=BG)
    hdr.pack(fill="x")
    tk.Label(hdr, text="●", fg=ACC, bg=BG, font=("Segoe UI", 12, "bold")).pack(side="left")
    tk.Label(hdr, text="FramePulse", fg=INK, bg=BG, font=("Segoe UI Semibold", 14)).pack(side="left", padx=(6, 0))
    tk.Label(hdr, text="PC AGENT", fg=FNT, bg=BG, font=("Segoe UI Semibold", 9)).pack(side="right", pady=(4, 0))
    tk.Label(out, text="Sign in with the same account as in the mobile app.", fg=MUT, bg=BG, font=("Segoe UI", 9), anchor="w").pack(fill="x", pady=(6, 14))
    tabs = tk.Frame(out, bg=CARD, highlightbackground=BRD, highlightthickness=1, padx=3, pady=3)
    tabs.pack(fill="x", pady=(0, 14))
    b_in = tk.Button(tabs, text="Sign In", bd=0, relief="flat", cursor="hand2", font=("Segoe UI Semibold", 9), pady=6)
    b_up = tk.Button(tabs, text="Sign Up", bd=0, relief="flat", cursor="hand2", font=("Segoe UI Semibold", 9), pady=6)
    b_in.pack(side="left", fill="x", expand=True)
    b_up.pack(side="left", fill="x", expand=True)
    card = tk.Frame(out, bg=CARD, highlightbackground=BRD, highlightthickness=1, padx=16, pady=14)
    card.pack(fill="x")
    tk.Label(card, text="EMAIL", fg=FNT, bg=CARD, font=("Segoe UI Semibold", 8)).pack(anchor="w")
    ev = tk.StringVar(value=current_email)
    ee = tk.Entry(card, textvariable=ev, bg=INP, fg=INK, insertbackground=INK, relief="flat", font=("Segoe UI", 10), highlightbackground=BRD, highlightthickness=1)
    ee.pack(fill="x", ipady=6, pady=(4, 12))
    tk.Label(card, text="PASSWORD (MIN. 8 CHARS)", fg=FNT, bg=CARD, font=("Segoe UI Semibold", 8)).pack(anchor="w")
    pv = tk.StringVar(value=current_password)
    pe = tk.Entry(card, textvariable=pv, show="•", bg=INP, fg=INK, insertbackground=INK, relief="flat", font=("Segoe UI", 10), highlightbackground=BRD, highlightthickness=1)
    pe.pack(fill="x", ipady=6, pady=(4, 6))
    sv = tk.BooleanVar(value=False)
    tk.Checkbutton(card, text="Show password", variable=sv, command=lambda: pe.config(show="" if sv.get() else "\u2022"), bg=CARD, fg=MUT, selectcolor=INP, activebackground=CARD, activeforeground=INK, bd=0, highlightthickness=0, font=("Segoe UI", 8)).pack(anchor="w")
    st = tk.Label(out, text="", fg=DNG, bg=BG, font=("Segoe UI", 9), wraplength=350, justify="left", anchor="w")
    st.pack(fill="x", pady=(10, 0))
    act = tk.Frame(out, bg=BG)
    act.pack(fill="x", side="bottom", pady=(12, 0))
    sub = tk.Button(act, text="Sign In", bg=ACC, fg=ACT, activebackground="#2dd4bf", activeforeground=ACT, bd=0, relief="flat", cursor="hand2", font=("Segoe UI Semibold", 10), padx=18, pady=8)
    sub.pack(side="right")
    def set_m(m: str) -> None:
        mode["v"] = m; st.config(text="")
        b_in.config(bg=INP if m == "login" else CARD, fg=INK if m == "login" else MUT)
        b_up.config(bg=INP if m == "register" else CARD, fg=INK if m == "register" else MUT)
        sub.config(text="Sign In" if m == "login" else "Create Account")
    b_in.config(command=lambda: set_m("login")); b_up.config(command=lambda: set_m("register")); set_m("login")
    def do_out() -> None:
        _save_credentials("", "", cfg_path); res.append(("", "")); on_saved("", "") if callable(on_saved) else None; r.destroy()
    if current_email: tk.Button(act, text="Sign Out", command=do_out, bg=CARD, fg=DNG, activebackground=INP, activeforeground=DNG, bd=0, relief="flat", cursor="hand2", font=("Segoe UI Semibold", 9), padx=12, pady=8).pack(side="left")
    def do_sub(_e=None) -> None:
        em, pw = ev.get().strip(), pv.get()
        if not em or "@" not in em or len(pw) < 8: st.config(fg=DNG, text="Enter valid email and password (min 8 chars)."); return
        sub.config(state="disabled", text="Signing in..."); st.config(fg=MUT, text="Connecting to FramePulse..."); r.update_idletasks()
        try:
            _authenticate_neon(neon_url, neon_auth_url, mode["v"], em, pw); _save_credentials(em, pw, cfg_path); res.append((em, pw)); on_saved(em, pw) if callable(on_saved) else None; r.destroy()
        except Exception as exc:
            sub.config(state="normal", text="Sign In" if mode["v"] == "login" else "Create Account"); st.config(fg=DNG, text=str(exc))
    sub.config(command=do_sub); r.bind("<Return>", do_sub); ee.focus_set(); r.mainloop()
    return res[-1] if res else None
