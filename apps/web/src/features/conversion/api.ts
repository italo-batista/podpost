/**
 * Client for the public PodPost conversion API (`contracts/openapi.yaml`).
 *
 * Requests are same-origin by default; set `VITE_API_BASE_URL` at build time to target a
 * different API origin.
 */
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

/** Conversion lifecycle state. `completed`, `failed`, and `expired` are terminal. */
export type ConversionState =
  "queued" | "processing" | "completed" | "failed" | "expired";

/** Browser-safe instance configuration shown before upload. */
export interface PublicConfiguration {
  /** Largest accepted PDF upload, in bytes. */
  max_upload_bytes: number;
  /** Provider labels disclosed to the user before their document is sent. */
  providers: string[];
  privacy_policy_url: string;
}

/**
 * Public conversion snapshot. `id` is an unguessable capability: anyone holding it can
 * read the conversion and download its audio until it expires.
 */
export interface Conversion {
  id: string;
  state: ConversionState;
  stage?: string;
  progress_percent?: number | null;
  created_at: string;
  updated_at: string;
  expires_at?: string | null;
  /** Stable failure code plus a user-safe localized message. */
  failure?: { code: string; message: string } | null;
  events_url: string;
  /** Present only once the conversion is completed and not expired. */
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

/** Fetch the instance configuration; rejects with the API's safe message on failure. */
export async function getPublicConfiguration(): Promise<PublicConfiguration> {
  return decode<PublicConfiguration>(
    await fetch(`${API_BASE}/api/v1/config`, { credentials: "same-origin" }),
  );
}

/**
 * Upload a PDF and start a conversion.
 *
 * @param file - PDF selected by the user.
 * @returns The queued conversion (HTTP 202).
 * @throws Error with the API's user-safe message for validation, limit, or availability
 *   failures.
 */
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

/** Fetch the latest snapshot of a conversion, bypassing HTTP caches. */
export async function getConversion(id: string): Promise<Conversion> {
  return decode<Conversion>(
    await fetch(`${API_BASE}/api/v1/conversions/${encodeURIComponent(id)}`, {
      credentials: "same-origin",
      cache: "no-store",
    }),
  );
}

/**
 * Subscribe to server-sent conversion updates.
 *
 * @param conversion - Conversion whose `events_url` is streamed.
 * @param onUpdate - Called with each new snapshot.
 * @param onError - Called on connection errors or an unparseable event.
 * @returns A function that closes the stream.
 */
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
