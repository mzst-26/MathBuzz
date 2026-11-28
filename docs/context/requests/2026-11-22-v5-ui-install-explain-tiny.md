# v5 request (owner, 22 Nov 2026 12:54), verbatim

the ussage and credit limit rules apply here too:UI, Installation, Explain-It-Back & Ultra-Lightweight Models
Implement the following improvements while preserving the existing application functionality, architecture, and coding conventions.

1. Read Aloud Controls: Display very small, thin, unobtrusive voice controls alongside read-aloud content, including pause, stop, slow down, and other relevant playback controls. Move all read-aloud settings out of the Display section into a dedicated Read Aloud settings section. Add a small settings icon beside Read Aloud controls that opens these settings when clicked.
2. One-Click Installation: Replace command-line installation requirements for tools with simple installation buttons. Apply the same approach to voices, models, and any future components requiring installation. Automatically detect whether the user's machine runs Windows, Linux, or macOS and perform the appropriate installation when the user clicks Install.
3. Automatic First-Time Setup: When users download the project from GitHub and launch it using `./start`, automatically detect their operating system, install an initial predefined list of tools, voices, and models, and preload them into the hub before starting the application server.
4. Explain-It-Back: When the user activates Explain It Back, hide the relevant learning content visually by blurring its text while keeping the content available internally. Keep it hidden until the user either cancels Explain It Back or submits their answer. Change the Save button to Submit and implement automatic answer checking. Remove the manual Check button entirely. Use an extremely small, lightweight model for automatic checking.
5. Ultra-Lightweight Models — Major Priority: Research, identify, and implement exceptionally capable models with fewer than one billion parameters. They must perform extremely well on laptops with limited hardware specifications and deliver course-generation and content-generation quality comparable to much larger, heavier models. Investigate specialised fine-tuning, distillation, quantisation, task-specific models, and other optimisation techniques. Do not settle for simply choosing the smallest available model; prioritise actual teaching quality, reasoning capability, reliability, and minimal memory consumption.

Research first, evaluate available approaches, plan the architecture, divide implementation into small tasks, and delegate independent work to parallel subagents. Then implement, test, benchmark, and verify everything. Prioritise clean UI, minimal resource consumption, local operation, and production-quality engineering.

"The usage and credit limit rules" = section 11 of the v4 request, in AGENTS.md.
