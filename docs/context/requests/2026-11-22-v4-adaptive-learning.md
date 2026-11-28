# Adaptive Learning, Lightweight AI, Continuous Personalisation & Course Sharing

Research, design, and implement an intelligent learning system that adapts to each user's available time, cognitive capacity, existing knowledge, learning preferences, and engagement.

## 1. Adaptive Course Generation

Users have different learning capacities. Some have limited working memory, prefer short courses, or cannot wait hours for course generation.

Design a clean, intuitive UI that lets users choose:

- How quickly they want to learn.
- How short or extensive the course should be.
- How deeply they want to understand the subject.
- How much information they want presented at once.
- Their preferred learning pace and level of detail.

Do not expose model names or technical AI settings. Present simple learning preferences to the user, then intelligently select and configure the appropriate models behind the scenes based on available hardware, memory, latency, quality requirements, and course preferences.

## 2. Research Lightweight Frontier-Level Models

Research how small, ultra-lightweight models can achieve exceptional performance through techniques such as knowledge distillation, specialised fine-tuning, synthetic training data, quantisation, pruning, model routing, and other relevant techniques.

Identify the best practical approaches, experiment with them, and evaluate their actual performance.

Prioritise models that deliver excellent teaching, reasoning, and summarisation capabilities while consuming minimal RAM and computational resources.

## 3. Intelligent Course Research and Generation

When users provide no learning materials, conduct thorough initial research using reliable educational courses, academic sources, authoritative documentation, and other trustworthy references.

- Synthesise reliable information into structured, high-quality courses.
- Preserve source references and distinguish established facts from uncertainty.
- If sufficient reliable knowledge exists locally, proceed without unnecessary research.
- If neither reliable sources nor sufficient knowledge are available, ask the user for the missing context rather than inventing content.

Make course generation progressive. Users should receive useful learning content quickly rather than waiting hours for an entire course to finish generating. Allow deeper sections and supplementary material to be generated progressively.

## 4. Extremely Lightweight Background Learning

A major problem is excessive model memory consumption, even after course generation has finished.

Redesign the background refinement architecture.

After a course is generated, all continuous improvement, enrichment, correction, and optimisation tasks must use ultra-lightweight models wherever possible.

Process only small, clearly defined sections at a time. Each section must have access to the relevant context explaining how it connects to the rest of the course.

Design a local, structured knowledge graph or a more suitable architecture combining:

- Course and lesson dependency relationships.
- Section-level context and metadata.
- Source and reference tracking.
- Versioning and change history.
- Efficient retrieval of relevant surrounding material.
- Identification of inconsistencies and knowledge gaps.

Avoid repeatedly loading entire courses into model context. Ensure background processing never unnecessarily competes with active learning sessions for memory or computational resources.

## 5. Interactive Learning and Contextual Questions

Allow users to select any specific part of their learning material, including text, diagrams, charts, examples, and other visual elements, and ask questions specifically about that selection.

Provide a contextual tutor/design chat where users can:

- Ask questions about selected content.
- Request simpler explanations or deeper technical explanations.
- Request examples, exercises, diagrams, and visualisations.
- Ask the AI to create or improve learning materials.
- Explore related concepts without losing their position in the course.

Ensure the tutor understands the selected content and its wider context rather than answering as though the selection were an isolated question.

## 6. Continuous Feedback and Personalised Learning Memory

Collect feedback on every meaningful AI-generated learning output through a simple interface:

- Thumbs up.
- Thumbs down.
- Optional short explanation.

Automatically identify learning patterns from feedback, questions, repeated mistakes, engagement, completed exercises, and demonstrated understanding.

Maintain an evolving learner knowledge profile that identifies:

- Concepts the user understands well.
- Concepts they struggle with.
- Knowledge gaps and misconceptions.
- Topics requiring revision.
- Areas of curiosity and repeated questions.
- Appropriate future learning difficulty and pace.

Use this information to adapt explanations, examples, exercises, revision schedules, and future courses automatically. Distinguish demonstrated knowledge from assumptions and allow users to correct their learning profile.

## 7. Engagement Centre

Build a dedicated Engagement Centre that records and analyses learning interactions.

Track meaningful learning events, including questions, selected content, feedback, exercises, completion, revision patterns, and repeated difficulties.

Turn this information into actionable insights about what the user understands, where they struggle, how their knowledge develops, and what should be taught next.

Use these insights to continuously improve the learning experience rather than merely collecting analytics.

Keep learner data and engagement records local. Provide transparent privacy, retention, export, and deletion controls.

## 8. Portable Course Sharing — Local-First Architecture

Design a reliable way for users to share a completed course with anyone they choose.

This is particularly important because the application is local-first. Course sharing must not depend on a central database, hosted knowledge base, cloud account, or paid sharing service.

**Research the best architecture before implementing it.**

### What must be shared

The shared package must contain only the actual course content:

- Course title, description, and structure.
- Modules, lessons, sections, and learning objectives.
- All written educational content and explanations.
- Diagrams, charts, illustrations, and other course visuals.
- Relevant images and locally stored visual assets.
- Exercises, examples, and educational resources.
- Relevant source references and citations.
- The metadata required to reconstruct and display the course correctly.

Preserve the relationships between lessons, text, diagrams, and visual components so the recipient sees the original course as intended.

### What must never be shared

Strictly exclude:

- Chat conversations and chat history.
- User memory and personalised learning profiles.
- Learning progress and completion status.
- Engagement records and analytics.
- User feedback and private notes.
- Personal settings and private information.
- Background model history and internal processing records.
- Videos and video files.

The sharing mechanism must export the course itself, not the user's entire application state.

### Research and compare sharing methods

Investigate suitable approaches, including:

1. A portable, self-contained course archive that users can export and import.
2. A dedicated course package format with a manifest, structured content, and bundled visual assets.
3. Optional direct local-network sharing between devices without an external server or database.
4. Other suitable offline transfer methods that improve convenience.

Do not assume one approach is best without evaluating its trade-offs.

### Reliability and compatibility

Design the format to support:

- Integrity verification using file hashes or equivalent checks.
- Explicit package and schema versions.
- Compatibility checks when importing older courses.
- Validation of course structure and visual assets.
- Safe handling of malformed or untrusted imported files.
- Protection against archive traversal and malicious file contents.
- Clear import errors and recovery mechanisms.
- Future format upgrades without losing course content.

Imported courses must not silently overwrite existing courses. Give users control over importing, duplicating, or replacing existing content.

The recipient should be able to import and study the course independently, without needing the original creator's chat history, memory, account, or machine.

**Important:** Everything must remain local. Do not introduce cloud storage or a central sharing database. A portable file-based package should be the primary solution unless research demonstrates a better local-first architecture.

## 9. Research, Planning and Parallel Subagent Execution

Do not start coding immediately.

First, thoroughly research the technical problems, evaluate existing solutions, identify architectural trade-offs, and inspect the current application.

Then:

1. Produce a comprehensive architecture and implementation plan.
2. Break the work into small, independently testable tasks.
3. Identify task dependencies and define shared interfaces, data contracts, and integration requirements.
4. Assign as many independent tasks as practical to multiple parallel **Sunnet subagents**.
5. Give each subagent a precise scope, acceptance criteria, relevant context, and testing requirements.
6. Have subagents research, implement, and test their assigned work independently.
7. Keep overlapping file ownership to a minimum. Use isolated branches or worktrees where supported.
8. Have a coordinating agent review outputs, resolve conflicts, verify compatibility, and integrate completed work.
9. Run full integration and regression tests after combining the work.

Potential parallel workstreams include lightweight model research, adaptive course generation, local knowledge architecture, contextual tutoring, engagement analytics, learning memory, course export/import, package security, and UI improvements.

Do not divide work arbitrarily. Assign tasks according to technical dependencies and each subagent's strengths. Avoid having multiple agents independently redesign the same architecture.

Use subagents to accelerate implementation, not to compromise consistency or engineering quality.

## 10. Engineering and Verification Requirements

Research first, audit the existing implementation, identify architectural weaknesses, and develop a comprehensive implementation plan.

Then build and integrate the improvements systematically.

Use:

- Test-driven development (TDD).
- Unit, integration, and regression tests.
- Model evaluation and quality benchmarks.
- Performance and memory profiling.
- Course-generation latency measurements.
- Background processing resource benchmarks.
- Export/import integrity and security tests.
- Verification of local-only data handling.

Measure model quality, RAM consumption, generation latency, and background resource usage.

Preserve existing functionality and project conventions. Keep the architecture modular, efficient, maintainable, and consistent with the established engineering standards.

Update the local project documentation, decisions, task records, and agent handoff instructions throughout implementation.

## Ultimate Objective

Create a highly adaptive, exceptionally efficient, local-first AI learning platform that can teach users with different cognitive capacities, available time, hardware limitations, and existing knowledge.

The application must continuously understand how each user learns, improve their education without overwhelming them, operate efficiently on constrained hardware, and allow users to share complete educational courses through safe, portable, independent packages.

Research thoroughly, plan carefully, distribute implementation intelligently across parallel Sunnet subagents, and verify the finished system end to end. Do not stop at prototypes, recommendations, or partially implemented functionality.