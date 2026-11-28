// The learning preferences API: the choices in plain words and a preview of what a choice means.
import { req } from "../../lib/api";
import { isMock } from "../mock";

export interface ChoiceOption { value: string; label: string; help: string }
export interface ChoiceField { key: string; label: string; help: string; options: ChoiceOption[] }
export interface MinutesField { key: string; label: string; help: string; min: number; max: number; step: number; default: number }
export interface PreferenceChoices {
  defaults: Record<string, string | number>;
  fields: ChoiceField[];
  sessionMinutes: MinutesField;
}
export interface PreferencePreview {
  firstLessonMinutes: number; units: number; minutesPerUnit: number; totalMinutes: number;
  summary: string; detail: string;
}
export type LearningChoices = Record<string, string | number>;

export interface PrefsApi {
  get: () => Promise<PreferenceChoices>;
  preview: (prefs: LearningChoices, signal?: AbortSignal) => Promise<PreferencePreview>;
}

export const realPrefsApi: PrefsApi = {
  get: () => req<PreferenceChoices>("GET", "/preferences"),
  preview: (prefs, signal) => req<PreferencePreview>("POST", "/preferences/preview", { prefs }, signal),
};

const text = (key: string, label: string, help: string, options: [string, string, string][]): ChoiceField =>
  ({ key, label, help, options: options.map(([value, l, h]) => ({ value, label: l, help: h })) });

/** The same choices written here, used by the demo mode (?mock=1) where there is no server. */
export const mockChoices: PreferenceChoices = {
  defaults: { pace: "steady", length: "standard", depth: "working", chunk: "medium", detail: "balanced", modelSize: "auto", sessionMinutes: 30 },
  fields: [
    text("pace", "How quickly do you want to learn?", "Quicker means shorter lessons, ready sooner.", [["quick", "Quickly", "The essentials first, and your first lesson is ready fast."], ["steady", "Steadily", "A balanced pace with time to practise."], ["thorough", "Carefully", "Take your time, with more care and practice."]]),
    text("length", "How long should the course be?", "The number of units in the course.", [["short", "Short", "A few units on the core ideas."], ["standard", "Standard", "A full course of about six units."], ["extensive", "Extensive", "A long course that covers the topic widely."]]),
    text("depth", "How deeply do you want to understand it?", "How far each unit goes.", [["overview", "Overview", "Enough to follow the ideas and talk about them."], ["working", "Working knowledge", "Enough to use it on your own problems."], ["expert", "Expert", "The details, the edge cases and the reasons why."]]),
    text("chunk", "How much do you want to see at once?", "The size of each step in a lesson.", [["small", "A little at a time", "Short steps, one idea each."], ["medium", "A medium amount", "A few ideas in each step."], ["large", "A lot at once", "Longer steps that go further together."]]),
    text("detail", "How much detail do you like?", "How much each explanation says.", [["light", "Light", "Short and to the point."], ["balanced", "Balanced", "Clear explanations with an example."], ["rich", "Rich", "Full explanations with extra examples."]]),
    text("modelSize", "How heavy can the work be for this computer?", "Lighter work suits older laptops, lessons may be a little simpler.", [["auto", "Automatic", "Chosen from what this computer can do."], ["tiny", "Lightest (for older laptops)", "Very small helpers that run on almost any computer."]]),
  ],
  sessionMinutes: { key: "sessionMinutes", label: "How long is one study session?", help: "A unit is planned to fit about this many minutes.", min: 5, max: 120, step: 5, default: 30 },
};

/** A rough preview for demo mode, the same shape as the server's answer. */
export function mockPreview(prefs: LearningChoices): PreferencePreview {
  const units = ({ short: 3, standard: 6, extensive: 9 } as Record<string, number>)[String(prefs.length ?? "standard")] ?? 6;
  const first = prefs.pace === "quick" ? 1 : prefs.pace === "thorough" ? 3 : 2;
  const unitMin = Math.min(Number(prefs.sessionMinutes ?? 30), 25);
  return {
    firstLessonMinutes: first, units, minutesPerUnit: unitMin, totalMinutes: units * 4,
    summary: `About ${first} ${first === 1 ? "minute" : "minutes"} to the first lesson, ${units} units.`,
    detail: `Each unit takes about ${unitMin} minutes to study.`,
  };
}

export const prefsApi: PrefsApi = {
  get: () => (isMock() ? Promise.resolve(mockChoices) : realPrefsApi.get()),
  preview: (prefs, signal) => (isMock() ? Promise.resolve(mockPreview(prefs)) : realPrefsApi.preview(prefs, signal)),
};
