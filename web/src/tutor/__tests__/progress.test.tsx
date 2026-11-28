import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { TutorProgress } from "../TutorProgress";

describe("TutorProgress", () => {
  it("shows the stage in a polite live region and the caption", () => {
    const html = renderToString(<TutorProgress progress={{ stage: "Calculus specialist is reading your question", model: "qwen3:8b", device: "GPU" }} />);
    expect(html).toContain('aria-live="polite"');
    expect(html).toContain("Calculus specialist is reading your question");
    expect(html).toContain("qwen3:8b · on GPU · 0s");
  });
  it("shows only the elapsed time before the model is known", () => {
    expect(renderToString(<TutorProgress progress={{ stage: "Looking at your lesson and progress" }} />)).toContain(">0s<");
  });
});
