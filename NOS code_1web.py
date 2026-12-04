#NOS code

# Input NOI:
# 5, 7, 8, 9, 10, 11, 13, 14, 15, 16

import asyncio
import ast
import logging
import os
import shutil
import tempfile
import threading
import uuid
import zipfile
from collections import defaultdict
from pathlib import Path

import uvicorn
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pitchclock import ETInterval, ToneClock

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    tk = None
    filedialog = None
    messagebox = None
    ttk = None

BASE_DIR = Path(__file__).resolve().parent
SUPPORTED_NOI = (5, 7, 8, 9, 10, 11, 13, 14, 15, 16, 18)
OUTPUT_FOLDER = Path(
    os.environ.get(
        "NOS_OUTPUT_FOLDER",
        str(Path(tempfile.gettempdir()) / "nos_web_jobs"),
    )
)
TEMPLATES_FOLDER = BASE_DIR / "templates"


def generate_A01(select_noi):
    AA = [0] * select_noi
    AB = [0] * select_noi

    AB.append(select_noi)

    AC = AB
    A0 = AC + AA

    if len(A0) > select_noi:
        A0.pop()

    A1 = [i for i in range(select_noi * 2)]

    return A0, A1


def generate_binary(select_noi, Binary_nums, progress_callback=None):
    width = select_noi - 1
    total = 2 ** width
    update_interval = max(1, total // 100)

    for i in range(total):
        bits = [int(bit) for bit in format(i, f'0{width}b')]
        Binary_nums.append([0] + bits + [0] + bits)
        if progress_callback and ((i + 1) % update_interval == 0 or i + 1 == total):
            progress_callback((i + 1) / total)

    return Binary_nums


def generate_scales(Binary_nums, A0, A1, progress_callback=None):
    scales = []
    total = len(Binary_nums)
    update_interval = max(1, total // 100)

    for row_index, row in enumerate(Binary_nums):
        scale = []

        for i, bit in enumerate(row):
            if bit == 0:
                scale.append(A0[i])
            else:
                scale.append(A1[i])

        scales.append(scale)
        if progress_callback and (
            (row_index + 1) % update_interval == 0 or row_index + 1 == total
        ):
            progress_callback((row_index + 1) / total)

    return scales


def clean_scales(scales):
    result = []

    for scale in scales:
        new_scale = []

        for note in scale:
            if note != 0:
                new_scale.append(note)

        new_scale.insert(0, 0)
        result.append(new_scale)

    return result


def group_scales(scales_clean):
    grouped = defaultdict(list)

    for scale in scales_clean:
        grouped[len(scale)].append(scale)

    return dict(grouped)


def delta_scales(scales_clean, select_noi):
    result = []

    for scale in scales_clean:
        intervals = []

        for i in range(len(scale) - 1):
            intervals.append(scale[i + 1] - scale[i])

        intervals.append((2 * select_noi) - scale[-1])

        result.append(intervals)

    return result


def delta_grouped_scales(scales_group, select_noi):
    grouped_intervals = {}

    for length, scales in scales_group.items():
        interval_sets = []

        for scale in scales:
            intervals = []

            for i in range(len(scale) - 1):
                intervals.append(scale[i + 1] - scale[i])

            intervals.append((2 * select_noi) - scale[-1])

            interval_sets.append(intervals)

        grouped_intervals[length] = interval_sets

    return grouped_intervals


def Output(output, output_path):
    with open(output_path, "a") as file:
        file.write(str(output) + "\n")


def Split_list(grouped_intervals, output_path, progress_callback=None):
    total = sum(len(interval_sets) for interval_sets in grouped_intervals.values())
    completed = 0
    update_interval = max(1, total // 100)

    for _, interval_sets in grouped_intervals.items():
        for intervals in interval_sets:
            Output(intervals, output_path)
            completed += 1
            if progress_callback and (
                completed % update_interval == 0 or completed == total
            ):
                progress_callback(completed / total)


def rotate_scale(arrToSlice, output_path):
    slicedArr = []

    highestNum = max(arrToSlice)

    positions = np.where(np.array(arrToSlice) == highestNum)[0]

    i = len(arrToSlice)

    while len(positions) > 0 and (i - 1) in positions:
        positions = np.delete(positions, len(positions) - 1)
        i -= 1

    if len(positions) > 0:
        finalPosition = positions[-1]

        slicedArr = (
            arrToSlice[finalPosition + 1:]
            + arrToSlice[:finalPosition + 1]
        )
    else:
        slicedArr = arrToSlice

    with open(output_path, "a") as file:
        file.write(str(slicedArr) + "\n")

    return slicedArr


def sendtoslice(input_path, output_path, progress_callback=None):
    with open(input_path, "r") as file:
        total = sum(1 for line in file if line.strip())

    completed = 0
    update_interval = max(1, total // 100)
    with open(input_path, "r") as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            arrToSlice = ast.literal_eval(line)
            rotate_scale(arrToSlice, output_path)
            completed += 1
            if progress_callback and (
                completed % update_interval == 0 or completed == total
            ):
                progress_callback(completed / total)



def clear_dupe(input_path, output_path):
    lines_seen = set()
    with open(output_path, "w") as outfile:
        with open(input_path, "r") as infile:
            for line in infile:
                if line not in lines_seen:
                    outfile.write(line)
                    lines_seen.add(line)


def cull_scales(input_path, output_path):
    with open(output_path, "w") as outfile:
        with open(input_path, "r") as infile:
            for line in infile:
                intervals = ast.literal_eval(line.strip())

                scale_culled = intervals[:(len(intervals) // 2) - 1]

                outfile.write(str(scale_culled) + "\n")


def revert_scales(input_path, output_path):
    with open(output_path, "w") as outfile:
        with open(input_path, "r") as infile:
            for line in infile:
                intervals = ast.literal_eval(line.strip())

                scale_reverted = [0]

                for interval in intervals:
                    scale_reverted.append(scale_reverted[-1] + interval)

                outfile.write(str(scale_reverted) + "\n")


def generate_pitch_clocks(
    output_path,
    image_directory,
    selected_noi,
    progress_callback=None,
):
    scales = []
    with open(output_path, "r") as output_file:
        for line in output_file:
            if line.strip():
                scales.append(ast.literal_eval(line.strip()))

    if not scales:
        raise ValueError("The generated output contains no scales to display.")

    image_directory.mkdir(parents=True, exist_ok=True)
    for existing_image in image_directory.glob("pitch-clock-*.png"):
        existing_image.unlink()

    image_paths = []
    total = len(scales)
    for line_number, scale in enumerate(scales, start=1):
        if not scale:
            raise ValueError(f"Output line {line_number} contains an empty scale.")

        clock = ToneClock(
            filled_dots=[ETInterval(step) for step in scale],
            empty_dots=[ETInterval(step) for step in range(12)],
            angles=[ETInterval(scale[0]), ETInterval(0)],
            labels=[(ETInterval(selected_noi), f"NOI {selected_noi}")],
        )
        image_path = image_directory / f"pitch-clock-{line_number:06d}.png"
        clock.save(str(image_path))
        image_paths.append(image_path)
        if progress_callback:
            progress_callback(line_number, total)

    return image_paths


def create_pitch_clock_archive(image_paths, archive_path):
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for image_path in image_paths:
            archive.write(image_path, arcname=image_path.name)


def run_generation(select_noi, progress_callback=None, output_path=None):
    if select_noi not in SUPPORTED_NOI:
        raise ValueError(f"Unsupported NOI: {select_noi}")

    if output_path is None:
        output_path = BASE_DIR / "NOS.output.txt"
    else:
        output_path = Path(output_path)

    def report(percent, message):
        if progress_callback:
            progress_callback(percent, message)

    with tempfile.TemporaryDirectory(prefix="nos-") as working_directory:
        working_directory = Path(working_directory)
        intervals_path = working_directory / "intervals.txt"
        rotated_path = working_directory / "rotated.txt"
        unique_path = working_directory / "unique.txt"
        culled_path = working_directory / "culled.txt"
        staged_output_path = working_directory / "NOS.output.txt"

        report(0, "Preparing generation...")
        A0, A1 = generate_A01(select_noi)
        Binary_nums = []

        report(1, "Generating binary combinations...")
        Binary_nums = generate_binary(
            select_noi,
            Binary_nums,
            lambda fraction: report(1 + 29 * fraction, "Generating binary combinations..."),
        )

        report(30, "Building scales...")
        scales = generate_scales(
            Binary_nums,
            A0,
            A1,
            lambda fraction: report(30 + 35 * fraction, "Building scales..."),
        )

        report(65, "Cleaning scales...")
        scales_clean = clean_scales(scales)
        report(68, "Grouping scales...")
        scales_group = group_scales(scales_clean)

        report(70, "Calculating intervals...")
        delta_scales(scales_clean, select_noi)
        grouped_intervals = delta_grouped_scales(scales_group, select_noi)

        report(73, "Writing intervals...")
        Split_list(
            grouped_intervals,
            intervals_path,
            lambda fraction: report(73 + 7 * fraction, "Writing intervals..."),
        )

        report(80, "Ordering scales...")
        sendtoslice(
            intervals_path,
            rotated_path,
            lambda fraction: report(80 + 10 * fraction, "Ordering scales..."),
        )

        report(90, "Removing duplicates...")
        clear_dupe(rotated_path, unique_path)
        report(93, "Halving scales...")
        cull_scales(unique_path, culled_path)
        report(97, "Generating text output...")
        revert_scales(culled_path, staged_output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(staged_output_path, output_path)

    pitch_clock_directory = output_path.parent / f"NOS-{select_noi}-pitch-clocks"
    report(98, "Generating Pitch Clocks...")
    pitch_clock_paths = generate_pitch_clocks(
        output_path,
        pitch_clock_directory,
        select_noi,
        lambda completed, total: report(
            98 + 2 * completed / total,
            f"Generating Pitch Clock {completed} of {total}...",
        ),
    )

    report(100, f"Text output and {len(pitch_clock_paths)} Pitch Clocks are ready.")
    return output_path


class NOIApp:
    def __init__(self, root):
        self.root = root
        self.output_path = None
        self.pitch_clock_directory = None
        self.pitch_clock_paths = []
        self.pitch_clock_images = []
        self.selected_noi = None
        self.noi_value = tk.StringVar(value="10")
        self.progress_value = tk.DoubleVar(value=0)
        self.status_text = tk.StringVar(value="Choose an NOI to generate an output file.")

        root.title("NOS Scale Generator")
        root.geometry("700x700")
        root.minsize(520, 420)
        root.configure(bg="#f3f6fb")

        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TFrame", background="#f3f6fb")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("TLabel", background="#f3f6fb", foreground="#172033")
        style.configure("Card.TLabel", background="#ffffff", foreground="#172033")
        style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"))
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground="#586579")
        style.configure("TButton", font=("Segoe UI", 10), padding=(14, 9))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("Horizontal.TProgressbar", troughcolor="#e5eaf2", background="#2463eb")

        scroll_frame = ttk.Frame(root)
        scroll_frame.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(
            scroll_frame,
            bg="#f3f6fb",
            highlightthickness=0,
            borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(
            scroll_frame,
            orient="vertical",
            command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        container = ttk.Frame(self.canvas, padding=30)
        canvas_window = self.canvas.create_window(
            (0, 0),
            window=container,
            anchor="nw",
        )
        container.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfigure(canvas_window, width=event.width),
        )
        root.bind_all("<MouseWheel>", self._on_mousewheel)

        ttk.Label(container, text="NOS Scale Generator", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="Select an input NOI, generate the scales, then save the output file.",
            style="Subtitle.TLabel",
            wraplength=500,
        ).pack(anchor="w", pady=(6, 22))

        card = ttk.Frame(container, style="Card.TFrame", padding=24)
        card.pack(fill="x")
        ttk.Label(card, text="Input NOI", style="Card.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.noi_dropdown = ttk.Combobox(
            card,
            textvariable=self.noi_value,
            values=SUPPORTED_NOI,
            state="readonly",
            width=18,
            font=("Segoe UI", 11),
        )
        self.noi_dropdown.pack(anchor="w", pady=(8, 18))

        self.generate_button = ttk.Button(
            card,
            text="Generate output",
            style="Accent.TButton",
            command=self.start_generation,
        )
        self.generate_button.pack(anchor="w")

        self.progress_bar = ttk.Progressbar(
            container,
            variable=self.progress_value,
            maximum=100,
            mode="determinate",
        )
        self.progress_bar.pack(fill="x", pady=(26, 8))
        ttk.Label(container, textvariable=self.status_text, style="Subtitle.TLabel").pack(anchor="w")

        preview = ttk.Frame(container, style="Card.TFrame", padding=14)
        preview.pack(fill="x", pady=(16, 0))
        ttk.Label(
            preview,
            text="Pitch Clock outputs",
            style="Card.TLabel",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")
        self.pitch_clock_gallery = ttk.Frame(preview, style="Card.TFrame")
        self.pitch_clock_gallery.pack(fill="x", pady=(10, 0))
        self.pitch_clock_placeholder = ttk.Label(
            self.pitch_clock_gallery,
            text="A Pitch Clock will be shown for each NOS output line.",
            style="Card.TLabel",
        )
        self.pitch_clock_placeholder.pack(anchor="w")

        footer = ttk.Frame(container)
        footer.pack(fill="x", pady=(25, 0))
        self.download_button = tk.Button(
            footer,
            text="Download text output",
            command=self.download_output,
            state="disabled",
            font=("Segoe UI", 10, "bold"),
            foreground="#ffffff",
            background="#2463eb",
            activeforeground="#ffffff",
            activebackground="#1d4ed8",
            disabledforeground="#ffffff",
            relief="flat",
            borderwidth=0,
            padx=14,
            pady=16,
            cursor="hand2",
        )
        self.download_button.pack(side="right")
        self.pitch_clock_download_button = tk.Button(
            footer,
            text="Download all Pitch Clocks (.zip)",
            command=self.download_pitch_clocks,
            state="disabled",
            font=("Segoe UI", 10, "bold"),
            foreground="#ffffff",
            background="#2463eb",
            activeforeground="#ffffff",
            activebackground="#1d4ed8",
            disabledforeground="#ffffff",
            relief="flat",
            borderwidth=0,
            padx=14,
            pady=16,
            cursor="hand2",
        )
        self.pitch_clock_download_button.pack(side="left")

    def _update_scroll_region(self, event):
        self.canvas.configure(scrollregion=(0, 0, event.width, event.height))

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(-int(event.delta / 120), "units")

    def start_generation(self):
        self.selected_noi = int(self.noi_value.get())
        self.output_path = None
        self.pitch_clock_directory = None
        self.pitch_clock_paths = []
        self.pitch_clock_images = []
        for child in self.pitch_clock_gallery.winfo_children():
            child.destroy()
        self.pitch_clock_placeholder = ttk.Label(
            self.pitch_clock_gallery,
            text="Generating Pitch Clocks...",
            style="Card.TLabel",
        )
        self.pitch_clock_placeholder.pack(anchor="w")
        self.generate_button.configure(state="disabled")
        self.noi_dropdown.configure(state="disabled")
        self.download_button.configure(state="disabled")
        self.pitch_clock_download_button.configure(state="disabled")
        self.progress_value.set(0)
        self.status_text.set("Starting generation...")
        threading.Thread(
            target=self._generate_in_background,
            args=(self.selected_noi,),
            daemon=True,
        ).start()

    def _generate_in_background(self, select_noi):
        try:
            output_path = run_generation(
                select_noi,
                lambda percent, message: self.root.after(
                    0, self._update_progress, percent, message
                ),
            )
        except Exception as error:
            self.root.after(0, self._generation_failed, str(error))
            return
        self.root.after(0, self._generation_complete, output_path)

    def _update_progress(self, percent, message):
        self.progress_value.set(percent)
        self.status_text.set(message)

    def _generation_complete(self, output_path):
        self.output_path = output_path
        self.pitch_clock_directory = output_path.parent / (
            f"NOS-{self.selected_noi}-pitch-clocks"
        )
        self.pitch_clock_paths = sorted(
            self.pitch_clock_directory.glob("pitch-clock-*.png")
        )
        if not self.pitch_clock_paths:
            self._generation_failed("No Pitch Clock images were generated.")
            return

        self.progress_value.set(100)
        self.status_text.set(
            f"Complete. Generated {len(self.pitch_clock_paths)} Pitch Clocks."
        )
        self.generate_button.configure(state="normal")
        self.noi_dropdown.configure(state="readonly")
        self.download_button.configure(state="normal")
        self.pitch_clock_download_button.configure(state="normal")
        self.pitch_clock_placeholder.pack_forget()
        self._render_pitch_clock_batch(0)

    def _render_pitch_clock_batch(self, start_index):
        batch_end = min(start_index + 8, len(self.pitch_clock_paths))
        try:
            for index in range(start_index, batch_end):
                image = tk.PhotoImage(
                    master=self.root,
                    file=str(self.pitch_clock_paths[index]),
                )
                self.pitch_clock_images.append(image)

                card = ttk.Frame(
                    self.pitch_clock_gallery,
                    style="Card.TFrame",
                    padding=12,
                )
                card.pack(fill="x", pady=(0, 10))
                ttk.Label(
                    card,
                    text=f"NOS output line {index + 1}",
                    style="Card.TLabel",
                    font=("Segoe UI", 10, "bold"),
                ).pack(anchor="w")
                ttk.Label(
                    card,
                    image=image,
                    style="Card.TLabel",
                ).pack(anchor="center", pady=(8, 0))
        except tk.TclError as error:
            self.status_text.set("Pitch Clocks were generated, but a preview could not load.")
            messagebox.showerror("Preview unavailable", str(error), parent=self.root)
            return

        if batch_end < len(self.pitch_clock_paths):
            self.status_text.set(
                f"Loading Pitch Clock previews: {batch_end} of {len(self.pitch_clock_paths)}..."
            )
            self.root.after_idle(self._render_pitch_clock_batch, batch_end)
        else:
            self.status_text.set(
                f"Complete. Generated {len(self.pitch_clock_paths)} Pitch Clocks."
            )

    def _generation_failed(self, error_message):
        self.status_text.set("Generation failed.")
        self.generate_button.configure(state="normal")
        self.noi_dropdown.configure(state="readonly")
        messagebox.showerror("Generation failed", error_message, parent=self.root)

    def download_output(self):
        if self.output_path is None or not self.output_path.is_file():
            messagebox.showerror("Output unavailable", "Generate an output file first.", parent=self.root)
            return

        destination = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save generated output",
            initialdir=str(self.output_path.parent),
            initialfile=f"NOS-{self.selected_noi}-output.txt",
            defaultextension=".txt",
            filetypes=(("Text files", "*.txt"), ("All files", "*.*")),
        )
        if not destination:
            return

        try:
            shutil.copy2(self.output_path, destination)
        except OSError as error:
            messagebox.showerror("Download failed", str(error), parent=self.root)
            return

        self.status_text.set(f"Output saved to {Path(destination).name}.")

    def download_pitch_clocks(self):
        if not self.pitch_clock_paths or any(
            not image_path.is_file() for image_path in self.pitch_clock_paths
        ):
            messagebox.showerror(
                "Pitch Clocks unavailable",
                "Generate an output first.",
                parent=self.root,
            )
            return

        destination = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save all Pitch Clocks",
            initialdir=str(self.pitch_clock_paths[0].parent.parent),
            initialfile=f"NOS-{self.selected_noi}-pitch-clocks.zip",
            defaultextension=".zip",
            filetypes=(("ZIP archives", "*.zip"), ("All files", "*.*")),
        )
        if not destination:
            return

        try:
            create_pitch_clock_archive(self.pitch_clock_paths, destination)
        except OSError as error:
            messagebox.showerror("Download failed", str(error), parent=self.root)
            return

        self.status_text.set(
            f"Saved {len(self.pitch_clock_paths)} Pitch Clocks to {Path(destination).name}."
        )


logger = logging.getLogger(__name__)
app = FastAPI(title="NOS Scale Generator")
JOBS = {}
JOBS_LOCK = threading.Lock()
GENERATION_SEMAPHORE = asyncio.Semaphore(1)


class GenerationRequest(BaseModel):
    noi: int


def get_job(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return dict(job) if job is not None else None


async def run_generation_job(job_id):
    try:
        async with GENERATION_SEMAPHORE:
            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is None:
                    return
                job["status"] = "running"
                job["message"] = "Starting generation..."
                job_snapshot = dict(job)

            def progress_callback(percent, message):
                with JOBS_LOCK:
                    job = JOBS.get(job_id)
                    if job is not None:
                        job.update({
                            "percent": min(percent, 99),
                            "message": message,
                        })

            output_path = Path(job_snapshot["output_path"])
            await asyncio.to_thread(
                run_generation,
                job_snapshot["noi"],
                progress_callback,
                output_path,
            )

            image_directory = Path(job_snapshot["image_directory"])
            image_paths = sorted(image_directory.glob("pitch-clock-*.png"))
            if not output_path.is_file() or not image_paths:
                raise RuntimeError("Generation finished without all expected outputs.")

            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is not None:
                    job.update({
                        "percent": 99,
                        "message": "Preparing Pitch Clock download...",
                    })

            zip_path = Path(job_snapshot["zip_path"])
            await asyncio.to_thread(
                create_pitch_clock_archive,
                image_paths,
                zip_path,
            )
            output_text = output_path.read_text(encoding="utf-8")

            with JOBS_LOCK:
                job = JOBS.get(job_id)
                if job is not None:
                    job.update({
                        "status": "complete",
                        "percent": 100,
                        "message": "Generation complete.",
                        "output": output_text,
                        "line_count": len(image_paths),
                    })
    except Exception as error:
        logger.exception("NOS generation job %s failed", job_id)
        with JOBS_LOCK:
            job = JOBS.get(job_id)
            if job is not None:
                job.update({
                    "status": "error",
                    "message": "Generation failed.",
                    "error": str(error),
                })


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def index():
    index_file = TEMPLATES_FOLDER / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=500, detail="Web interface template is missing.")
    return FileResponse(index_file, media_type="text/html")


@app.post("/api/jobs", status_code=202)
async def create_job(request: GenerationRequest):
    if request.noi not in SUPPORTED_NOI:
        raise HTTPException(
            status_code=422,
            detail=f"NOI must be one of: {', '.join(map(str, SUPPORTED_NOI))}.",
        )

    job_id = uuid.uuid4().hex
    job_folder = OUTPUT_FOLDER / job_id
    image_directory = job_folder / f"NOS-{request.noi}-pitch-clocks"
    output_path = job_folder / f"NOS-{request.noi}-output.txt"
    zip_path = job_folder / f"NOS-{request.noi}-pitch-clocks.zip"
    job_folder.mkdir(parents=True, exist_ok=False)

    with JOBS_LOCK:
        JOBS[job_id] = {
            "status": "queued",
            "percent": 0,
            "message": "Queued for generation.",
            "noi": request.noi,
            "output_path": str(output_path),
            "image_directory": str(image_directory),
            "zip_path": str(zip_path),
        }

    asyncio.create_task(run_generation_job(job_id))
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
async def get_job_status(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found.")

    response = {
        "status": job["status"],
        "percent": job["percent"],
        "message": job["message"],
    }
    if job.get("error"):
        response["error"] = job["error"]
    return response


@app.get("/api/jobs/{job_id}/result")
async def get_job_result(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    if job["status"] != "complete":
        raise HTTPException(status_code=409, detail="Generation is not complete.")

    return {
        "noi": job["noi"],
        "output": job["output"],
        "line_count": job["line_count"],
        "files": {
            "output": f"/api/jobs/{job_id}/files/output",
            "pitch_clocks_zip": f"/api/jobs/{job_id}/files/pitch-clocks.zip",
        },
        "pitch_clocks": [
            {
                "line": line_number,
                "url": f"/api/jobs/{job_id}/clocks/{line_number}",
            }
            for line_number in range(1, job["line_count"] + 1)
        ],
    }


@app.get("/api/jobs/{job_id}/files/{file_type}")
async def download_job_file(job_id: str, file_type: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    if job["status"] != "complete":
        raise HTTPException(status_code=409, detail="Generation outputs are not ready.")

    files = {
        "output": (Path(job["output_path"]), "text/plain"),
        "pitch-clocks.zip": (Path(job["zip_path"]), "application/zip"),
    }
    if file_type not in files:
        raise HTTPException(status_code=404, detail="Output not found.")

    file_path, media_type = files[file_type]
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Output file not found.")
    return FileResponse(
        file_path,
        media_type=media_type,
        filename=file_path.name,
    )


@app.get("/api/jobs/{job_id}/clocks/{line_number}")
async def get_pitch_clock(job_id: str, line_number: int):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    if job["status"] != "complete":
        raise HTTPException(status_code=409, detail="Pitch Clocks are not ready.")
    if not 1 <= line_number <= job["line_count"]:
        raise HTTPException(status_code=404, detail="Pitch Clock not found.")

    image_path = (
        Path(job["image_directory"]) / f"pitch-clock-{line_number:06d}.png"
    )
    if not image_path.is_file():
        raise HTTPException(status_code=404, detail="Pitch Clock image not found.")
    return FileResponse(image_path, media_type="image/png")


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
    )