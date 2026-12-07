

# AI Video Dataset Studio

<img width="1920" height="1235" alt="AI-Video-Dataset-Studıo-picture" src="https://github.com/user-attachments/assets/f148b9d3-4027-42ea-9aa1-1ab40e5e31e3" />






AI-powered video dataset preparation for generative video model training.

[![Download for Windows](https://img.shields.io/badge/Download_for_Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/waybe123/AI-Video-Dataset-Studio/releases/download/v1.0.0/AI.Video.Dataset.Studio.Setup.exe)

[![Install on RunPod](https://img.shields.io/badge/Install%20on%20RunPod-FF6B00?style=for-the-badge)](#runpod-installation)

## Supported Models

- Wan 2.2
- HunyuanVideo 1.5
- LTX-Video
- CogVideoX
- Mochi 1

## Supported Categories

Automotive, Aviation, Marine, Architecture and Nature.

## Features

- Automatic video inspection and normalization
- Scene detection and model-specific clip generation
- AI-powered smart cropping
- Video quality analysis
- Duplicate detection
- Automatic English captions
- Adaptive GPU memory management
- Parallel video processing
- Dataset packaging and ZIP export
- Local video uploads and storage browsing

## Technology Stack

Python, FastAPI, React, TypeScript, Tailwind CSS,
PyTorch, CUDA, FFmpeg, OpenCV, Qwen2.5-VL and Grounding DINO.

## RunPod Installation

### 1. Create a GPU Pod

- Ubuntu 24.04 and Python 3.12 recommended.
- NVIDIA CUDA-compatible GPU and compatible drivers.
- At least 60 GB of free storage recommended.
- Root access and internet connection.
- Configure HTTP ports `8888,7860` before deploying the Pod.
  - `8888`: JupyterLab and terminal access.
  - `7860`: AI Video Dataset Studio web interface.

> [!WARNING]
> Configure the required HTTP ports before deploying your RunPod instance.
> Editing an existing Pod may recreate its container and cause data loss
> on temporary container storage.
>
> Before changing Pod settings, back up your project, AI models,
> source videos and exported datasets.
> Use persistent storage for important files.

### 2. Clone the Repository

```bash
cd /workspace
git clone https://github.com/waybe123/AI-Video-Dataset-Studio.git
cd AI-Video-Dataset-Studio
```

### 3. Install Dependencies and AI Models

```bash
bash scripts/install_runpod.sh
```

The script automatically installs system dependencies, Python packages,
CUDA-enabled PyTorch, AI models and the React frontend.

Review the third-party model licenses before installation.

### 4. Start the Application

```bash
bash scripts/start_runpod.sh
```

Choose an access password containing at least 16 characters.

### 5. Open the Application

Open the RunPod Connect menu and select HTTP port `7860`.

- Username: `studio`
- Password: Your configured access password.

Use persistent storage to retain models, videos and exported datasets.
Always use password-protected startup.

The model downloader includes:

- Automatic download retries.
- Standard HTTP and Hugging Face Xet fallback.
- Adaptive download concurrency.
- Resumable downloads where supported.
- Extended connection timeouts.
- Reuse of previously downloaded model files.

If installation fails, rerun the installation command to resume.

The updated download system is pending end-to-end validation.

## Windows

Windows standalone release v1.0.0 is available.

Use the Download for Windows button at the top of this page to download the installer.

## Validation Status

Dataset generation has been tested on RunPod with an NVIDIA RTX A6000.

End-to-end model training compatibility has not yet been verified.
Mochi 1 requires additional embedding preparation for the selected legacy trainer.

## License

The application source code is licensed under the MIT License.

Third-party models retain their respective licenses.
Qwen2.5-VL-3B-Instruct is restricted to non-commercial
research and evaluation unless separately licensed.

See the licenses directory for model licenses and image credits.


