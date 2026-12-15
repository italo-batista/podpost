import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConversionStatus } from "../src/features/conversion/ConversionStatus";
import type { Conversion } from "../src/features/conversion/api";
import { PdfDropzone } from "../src/features/upload/PdfDropzone";
import { UploadPage } from "../src/features/upload/UploadPage";

class MockEventSource extends EventTarget {
  static instance: MockEventSource;
  readonly url: string;
  onerror: ((event: Event) => unknown) | null = null;
  close = vi.fn();

  constructor(url: string | URL) {
    super();
    this.url = String(url);
    MockEventSource.instance = this;
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PodPost upload requirements", () => {
  it("provides an accessible file chooser alongside drag and drop", () => {
    render(<PdfDropzone maxBytes={1024 * 1024} onFile={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Escolher PDF" })).toBeVisible();
    expect(screen.getByLabelText("Selecionar arquivo PDF")).toBeInTheDocument();
    expect(
      screen.getByRole("region", { name: "Área para soltar um arquivo PDF" }),
    ).toBeInTheDocument();
  });

  it("identifies the configured provider and privacy policy before upload", () => {
    render(
      <UploadPage
        configuration={{
          max_upload_bytes: 10 * 1024 * 1024,
          providers: ["Voz Exemplo"],
          privacy_policy_url: "https://example.com/privacy",
        }}
        onFile={vi.fn()}
      />,
    );
    expect(screen.getByText(/Voz Exemplo/)).toBeVisible();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByRole("radio")).toBeNull();
    expect(
      screen.getByRole("link", { name: "Consulte a política de privacidade" }),
    ).toHaveAttribute("href", "https://example.com/privacy");
  });

  it("rejects files that exceed the deployment limit", async () => {
    render(<PdfDropzone maxBytes={10} onFile={vi.fn()} />);
    const input = screen.getByLabelText("Selecionar arquivo PDF");
    const oversized = new File(["x".repeat(12)], "large.pdf", {
      type: "application/pdf",
    });
    fireEvent.change(input, { target: { files: [oversized] } });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /excede o limite/,
    );
  });

  it("accepts a PDF dropped into the accessible drop area", async () => {
    const onFile = vi.fn();
    render(<PdfDropzone maxBytes={1024 * 1024} onFile={onFile} />);
    const pdf = new File(["%PDF-1.4"], "sample.pdf", {
      type: "application/pdf",
    });

    fireEvent.drop(
      screen.getByRole("region", { name: "Área para soltar um arquivo PDF" }),
      {
        dataTransfer: {
          files: [pdf],
          types: ["Files"],
          items: [
            { kind: "file", type: "application/pdf", getAsFile: () => pdf },
          ],
        },
      },
    );

    await waitFor(() => expect(onFile).toHaveBeenCalledWith(pdf));
  });

  it("renders live conversion progress and a download only after completion", () => {
    vi.stubGlobal("EventSource", MockEventSource);
    const queued: Conversion = {
      id: "c".repeat(43),
      state: "queued",
      stage: "queued",
      progress_percent: 0,
      created_at: "2026-12-14T10:00:00Z",
      updated_at: "2026-12-14T10:00:00Z",
      events_url: "/api/v1/conversions/test/events",
      audio_url: null,
    };
    const onUpdate = vi.fn();
    const { rerender } = render(
      <ConversionStatus conversion={queued} onUpdate={onUpdate} />,
    );
    expect(screen.getByText("Na fila")).toBeVisible();
    expect(screen.queryByRole("link", { name: "Baixar áudio MP3" })).toBeNull();

    const processing: Conversion = {
      ...queued,
      state: "processing",
      stage: "synthesizing_audio",
      progress_percent: 60,
    };
    MockEventSource.instance.dispatchEvent(
      new MessageEvent("conversion", { data: JSON.stringify(processing) }),
    );
    expect(onUpdate).toHaveBeenCalledWith(processing);
    rerender(<ConversionStatus conversion={processing} onUpdate={onUpdate} />);
    expect(screen.getByText("synthesizing_audio")).toBeVisible();

    const completed: Conversion = {
      ...processing,
      state: "completed",
      stage: "completed",
      progress_percent: 100,
      audio_url: "/api/v1/conversions/test/audio",
    };
    rerender(<ConversionStatus conversion={completed} onUpdate={onUpdate} />);
    expect(
      screen.getByRole("link", { name: "Baixar áudio MP3" }),
    ).toHaveAttribute("href", completed.audio_url);
    expect(MockEventSource.instance.close).toHaveBeenCalled();
  });
});
