// The shared shape of an experience widget: its spec (checked on the server) and a report callback.
export interface ExperienceData { kind: string; spec: Record<string, unknown>; ask?: string }
export interface Report { action: string; correct?: boolean; score?: number }
export interface WidgetProps<S> { spec: S; report: (r: Report) => void }
