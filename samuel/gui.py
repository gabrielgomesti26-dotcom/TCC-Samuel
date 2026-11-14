"""Interface gráfica do assistente Samuel, usando Tkinter (biblioteca padrão)."""
from __future__ import annotations
import os
import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

from .core import DesktopActions, SamuelAgent, DEFAULT_MODEL, VISION_MODEL, OLLAMA_URL, is_windows

BG = "#101827"
CARD = "#18253A"
ENTRY = "#0D1726"
FG = "#F4F7FA"
MUTED = "#C1CBD8"
ACCENT = "#3DA9FC"
GOOD = "#70D6AC"
WARN = "#FFCA85"


class SamuelApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Samuel • Assistente local de acessibilidade")
        self.geometry("900x710")
        self.minsize(700, 570)
        self.configure(bg=BG)
        self.font_size = 13
        self.tts_on = tk.BooleanVar(value=False)
        self.model_name = tk.StringVar(value=DEFAULT_MODEL)
        self.status = tk.StringVar(value="Pronto para começar")
        self.busy = False
        self.events = queue.Queue()
        self.actions = DesktopActions(confirm=self._confirm_from_worker)
        self.agent = SamuelAgent(self.actions, on_step=lambda t: self.events.put(("step", t)))
        self._build()
        self.after(110, self._process_events)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Control-Return>", lambda _e: self._send())
        self.bind("<Control-plus>", lambda _e: self._change_font(1))
        self.bind("<Control-minus>", lambda _e: self._change_font(-1))
        self.bind("<F6>", lambda _e: self.message.focus_set())
        self.after(300, self.message.focus_set)

    def _build(self):
        container = tk.Frame(self, bg=BG, padx=24, pady=19)
        container.pack(fill="both", expand=True)
        tk.Label(container, text="SAMUEL", fg=FG, bg=BG, font=("Segoe UI", 26, "bold")).pack(anchor="w")
        tk.Label(container, text="Seu assistente local para usar o Windows com mais autonomia",
                 fg=MUTED, bg=BG, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 12))
        toolbar = tk.Frame(container, bg=BG)
        toolbar.pack(fill="x", pady=(0, 11))
        tk.Label(toolbar, text="Modelo:", fg=MUTED, bg=BG).pack(side="left")
        self.model_combo = ttk.Combobox(toolbar, textvariable=self.model_name, width=18,
                                        values=["qwen2.5:7b", "llama3.1:8b", "qwen2.5:3b"], state="normal")
        self.model_combo.pack(side="left", padx=(6, 14))
        tk.Checkbutton(toolbar, text="Ler respostas em voz alta", variable=self.tts_on, bg=BG, fg=FG,
                       activebackground=BG, activeforeground=FG, selectcolor=CARD,
                       font=("Segoe UI", 10)).pack(side="left")
        tk.Button(toolbar, text="A+", bg=CARD, fg=FG, relief="flat", command=lambda: self._change_font(1),
                  padx=10).pack(side="right", padx=(5, 0))
        tk.Button(toolbar, text="A−", bg=CARD, fg=FG, relief="flat", command=lambda: self._change_font(-1),
                  padx=10).pack(side="right")
        conversation = tk.Frame(container, bg=CARD, padx=14, pady=14,
                                highlightbackground="#32455F", highlightthickness=1)
        conversation.pack(fill="both", expand=True)
        tk.Label(conversation, text="Conversa e acompanhamento das ações", fg=FG, bg=CARD,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 7))
        inner = tk.Frame(conversation, bg=CARD)
        inner.pack(fill="both", expand=True)
        self.log = tk.Text(inner, height=5, wrap="word", bg=ENTRY, fg=FG, insertbackground=FG,
                           relief="flat", padx=12, pady=12, font=("Segoe UI", self.font_size),
                           spacing1=5, spacing3=8, state="disabled", selectbackground="#3865A3")
        scroll = ttk.Scrollbar(inner, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.log.tag_configure("you", foreground=ACCENT, font=("Segoe UI", self.font_size, "bold"))
        self.log.tag_configure("samuel", foreground=GOOD, font=("Segoe UI", self.font_size, "bold"))
        self.log.tag_configure("step", foreground=MUTED, font=("Segoe UI", self.font_size - 1))
        self._add_line("Samuel", "Olá! Você pode pedir tarefas em linguagem natural. Exemplo: abra o Bloco de Notas, escreva uma frase e salve o arquivo em Documentos.", "samuel")
        tk.Label(container, text="Escreva o que você quer fazer", fg=FG, bg=BG,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(13, 4))
        self.message = tk.Text(container, height=2, wrap="word", bg=ENTRY, fg=FG,
                               insertbackground=FG, relief="flat", padx=12, pady=10,
                               font=("Segoe UI", self.font_size))
        self.message.pack(fill="x")
        controls = tk.Frame(container, bg=BG)
        controls.pack(fill="x", pady=(10, 6))
        self.send_btn = tk.Button(controls, text="Executar pedido  (Ctrl+Enter)", command=self._send,
                                  bg=ACCENT, fg="#071523", activebackground="#7CC6FE", relief="flat",
                                  padx=17, pady=9, font=("Segoe UI", 11, "bold"), cursor="hand2")
        self.send_btn.pack(side="left")
        self.stop_btn = tk.Button(controls, text="Parar", command=self._stop, bg="#A94D55", fg=FG,
                                  relief="flat", padx=14, pady=9, font=("Segoe UI", 11))
        self.stop_btn.pack(side="left", padx=10)
        self.voice_btn = tk.Button(controls, text="Falar (offline)", command=self._listen, bg=CARD,
                                   fg=FG, relief="flat", padx=11, pady=9, font=("Segoe UI", 10))
        self.voice_btn.pack(side="right")
        tk.Label(container, textvariable=self.status, fg=WARN, bg=BG,
                 font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 1))
        note = "Ações com arquivos podem pedir confirmação. Para interromper cliques: leve o mouse a um canto do monitor principal."
        tk.Label(container, text=note, fg=MUTED, bg=BG, wraplength=820, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w")
        self.after(150, self._availability_text)

    def _availability_text(self):
        if not is_windows():
            self.status.set("Modo de demonstração: o controle de aplicativos precisa ser executado no Windows.")
        elif not VISION_MODEL:
            self.status.set("Modelo de visão não configurado; inspeção de botões e teclas continuam disponíveis.")
        else:
            self.status.set("Pronto. Modelo de visão local: " + VISION_MODEL)

    def _add_line(self, speaker: str, value: str, tag: str):
        self.log.configure(state="normal")
        self.log.insert("end", speaker + ": ", tag)
        self.log.insert("end", value.strip() + "\n\n", "step" if tag == "step" else ())
        self.log.configure(state="disabled")
        self.log.see("end")

    def _send(self):
        if self.busy:
            self.status.set("Samuel já está executando uma tarefa. Use Parar se necessário.")
            return
        msg = self.message.get("1.0", "end").strip()
        if not msg:
            self.status.set("Digite um pedido primeiro.")
            return
        self.message.delete("1.0", "end")
        self._add_line("Você", msg, "you")
        self.busy = True
        self.send_btn.configure(state="disabled")
        self.status.set("O Samuel está interpretando e executando o pedido…")
        self.agent.model = self.model_name.get().strip() or DEFAULT_MODEL
        threading.Thread(target=self._work, args=(msg,), daemon=True).start()

    def _work(self, text: str):
        try:
            reply = self.agent.ask(text)
        except Exception as exc:
            reply = f"Ocorreu um erro: {type(exc).__name__}: {exc}"
        self.events.put(("done", reply))

    def _confirm_from_worker(self, prompt: str) -> bool:
        ticket = {"ready": threading.Event(), "answer": False, "prompt": prompt}
        self.events.put(("confirm", ticket))
        ticket["ready"].wait(timeout=90)
        return bool(ticket["answer"])

    def _process_events(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "step":
                    self.status.set(str(payload)[:160])
                    self._add_line("Etapa", str(payload)[:200], "step")
                elif kind == "done":
                    self._add_line("Samuel", payload, "samuel")
                    self.status.set("Pedido finalizado. Confira o resultado no aplicativo.")
                    self.busy = False
                    self.send_btn.configure(state="normal")
                    if self.tts_on.get():
                        threading.Thread(target=self._speak, args=(payload,), daemon=True).start()
                elif kind == "confirm":
                    payload["answer"] = messagebox.askyesno("Samuel - confirmar ação", payload["prompt"], parent=self)
                    payload["ready"].set()
                elif kind == "speech":
                    self.message.delete("1.0", "end")
                    self.message.insert("1.0", payload)
                    self.status.set("Comando reconhecido. Confira o texto e clique em Executar pedido.")
                elif kind == "status":
                    self.status.set(str(payload))
        except queue.Empty:
            pass
        self.after(100, self._process_events)

    @staticmethod
    def _speak(text: str):
        try:
            import pyttsx3
            tts = pyttsx3.init()
            tts.setProperty("rate", 175)
            tts.say(text[:900])
            tts.runAndWait()
        except Exception:
            pass

    def _listen(self):
        if self.busy:
            self.status.set("Conclua a tarefa anterior antes de iniciar a gravação.")
            return
        self.status.set("Capturando áudio local por até 8 segundos…")
        threading.Thread(target=self._listen_work, daemon=True).start()

    def _listen_work(self):
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
            import json
            model_path = Path(os.getenv("VOSK_MODEL_PATH", "modelo-voz-pt"))
            if not model_path.exists():
                self.events.put(("status", "Voz não configurada: baixe o modelo Vosk em português e defina VOSK_MODEL_PATH."))
                return
            model = Model(str(model_path))
            reco = KaldiRecognizer(model, 16000)
            audio = sd.rec(8 * 16000, samplerate=16000, channels=1, dtype="int16")
            sd.wait()
            reco.AcceptWaveform(audio.tobytes())
            data = json.loads(reco.FinalResult())
            spoken = (data.get("text") or "").strip()
            if spoken:
                self.events.put(("speech", spoken))
            else:
                self.events.put(("status", "Não identifiquei uma frase. Tente novamente em ambiente silencioso."))
        except Exception as exc:
            self.events.put(("status", f"Microfone indisponível: {exc}"))

    def _stop(self):
        self.agent.stop = True
        self.status.set("Solicitada interrupção. A ação atual poderá terminar antes de parar.")

    def _change_font(self, amount: int):
        self.font_size = max(11, min(23, self.font_size + amount))
        self.log.configure(font=("Segoe UI", self.font_size))
        self.message.configure(font=("Segoe UI", self.font_size))
        self.log.tag_configure("you", font=("Segoe UI", self.font_size, "bold"))
        self.log.tag_configure("samuel", font=("Segoe UI", self.font_size, "bold"))
        self.log.tag_configure("step", font=("Segoe UI", self.font_size - 1))

    def _close(self):
        self.agent.stop = True
        self.destroy()