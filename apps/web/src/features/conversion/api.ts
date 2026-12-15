const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export type ConversionState =
  "queued" | "processing" | "completed" | "failed" | "expired";

export interface PublicConfiguration {
  max_upload_bytes: number;
  providers: string[];
  privacy_policy_url: string;
}

export interface Conversion {
  id: string;
  state: ConversionState;
  stage?: string;
  progress_percent?: number | null;
  created_at: string;
  updated_at: string;
  expires_at?: string | null;
  failure?: { code: string; message: string } | null;
  events_url: string;
  audio_url?: string | null;
}

interface Problem {
  code: string;
  message: string;
}

async function decode<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let problem: Problem | undefined;
    try {
      problem = (await response.json()) as Problem;
    } catch {
      // The response may be an empty or non-JSON error.
    }
    throw new Error(
      problem?.message ?? "Não foi possível concluir a solicitação.",
    );
  }
  return (await response.json()) as T;
}

export async function getPublicConfiguration(): Promise<PublicConfiguration> {
  return decode<PublicConfiguration>(
    await fetch(`${API_BASE}/api/v1/config`, { credentials: "same-origin" }),
  );
}

export async function createConversion(file: File): Promise<Conversion> {
  const form = new FormData();
  form.append("file", file);
  return decode<Conversion>(
    await fetch(`${API_BASE}/api/v1/conversions`, {
      method: "POST",
      body: form,
      credentials: "same-origin",
    }),
  );
}

export async function getConversion(id: string): Promise<Conversion> {
  return decode<Conversion>(
    await fetch(`${API_BASE}/api/v1/conversions/${encodeURIComponent(id)}`, {
      credentials: "same-origin",
      cache: "no-store",
    }),
  );
}

export function subscribeToConversion(
  conversion: Conversion,
  onUpdate: (conversion: Conversion) => void,
  onError: () => void,
): () => void {
  const source = new EventSource(`${API_BASE}${conversion.events_url}`);
  source.addEventListener("conversion", (event) => {
    try {
      onUpdate(JSON.parse((event as MessageEvent<string>).data) as Conversion);
    } catch {
      onError();
    }
  });
  source.onerror = onError;
  return () => source.close();
}
