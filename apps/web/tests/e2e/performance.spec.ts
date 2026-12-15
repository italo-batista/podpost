import { expect, test, type Page } from "@playwright/test";

const enabled = process.env.PODPOST_RUN_PERFORMANCE === "true";
const sampleCount = 20;
const conversionLimitMs = 10 * 60 * 1000;
const updateLimitMs = 3 * 1000;

function makeThirtyPagePdf(iteration: number): Buffer {
  const pageIds = Array.from({ length: 30 }, (_, index) => 4 + index * 2);
  const objects: string[] = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    `<< /Type /Pages /Kids [${pageIds.map((id) => `${id} 0 R`).join(" ")}] /Count 30 >>`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  for (let page = 1; page <= 30; page += 1) {
    const text = `PodPost performance sample ${iteration}, page ${page}.`;
    const stream = `BT /F1 12 Tf 24 96 Td (${text}) Tj ET`;
    objects.push(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Resources << /Font << /F1 3 0 R >> >> /Contents ${pageIds[page - 1] + 1} 0 R >>`,
      `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`,
    );
  }
  const chunks: Buffer[] = [Buffer.from("%PDF-1.4\n")];
  const offsets = [0];
  let length = chunks[0].length;
  objects.forEach((object, index) => {
    offsets.push(length);
    const chunk = Buffer.from(`${index + 1} 0 obj\n${object}\nendobj\n`);
    chunks.push(chunk);
    length += chunk.length;
  });
  const xrefOffset = length;
  let trailer = `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  trailer += offsets
    .slice(1)
    .map((offset) => `${String(offset).padStart(10, "0")} 00000 n \n`)
    .join("");
  trailer += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`;
  chunks.push(Buffer.from(trailer));
  return Buffer.concat(chunks);
}

async function measureVisibleUpdates(page: Page) {
  await page.addInitScript(() => {
    const samples: number[] = [];
    Object.assign(window, { __podpostUpdateLatencyMs: samples });
    const NativeEventSource = window.EventSource;
    const instrumentedEventSource = new Proxy(NativeEventSource, {
      construct(target, args, newTarget) {
        const source = Reflect.construct(
          target,
          args,
          newTarget,
        ) as EventSource;
        const nativeAddEventListener = source.addEventListener.bind(source);
        Object.defineProperty(source, "addEventListener", {
          value: (
            type: string,
            listener: EventListenerOrEventListenerObject,
            options?: boolean | AddEventListenerOptions,
          ) => {
            if (type !== "conversion") {
              nativeAddEventListener(type, listener, options);
              return;
            }
            nativeAddEventListener(
              type,
              (event) => {
                const data = JSON.parse((event as MessageEvent<string>).data);
                requestAnimationFrame(() =>
                  requestAnimationFrame(() => {
                    const labels: Record<string, string> = {
                      queued: "Na fila",
                      completed: "Seu PodPost está pronto",
                      failed: "Não foi possível concluir",
                      expired: "O prazo para download terminou",
                    };
                    const visible =
                      data.state === "processing"
                        ? document.body.innerText.includes(data.stage)
                        : document.body.innerText.includes(
                            labels[data.state] ?? data.stage,
                          );
                    samples.push(
                      visible
                        ? Date.now() - Date.parse(data.updated_at)
                        : Number.POSITIVE_INFINITY,
                    );
                  }),
                );
                if (typeof listener === "function")
                  listener.call(source, event);
                else listener.handleEvent(event);
              },
              options,
            );
          },
        });
        return source;
      },
    });
    Object.defineProperty(window, "EventSource", {
      configurable: true,
      value: instrumentedEventSource,
    });
  });
}

function percentile95(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.ceil(sorted.length * 0.95) - 1];
}

test("20 compatible 30-page conversions meet SC-001 and SC-006", async ({
  browser,
}) => {
  test.skip(
    !enabled,
    "Set PODPOST_RUN_PERFORMANCE=true against a configured deployment.",
  );
  test.setTimeout(60 * 60 * 1000);
  const completionTimes: number[] = [];
  const updateLatencies: number[] = [];
  for (let batchStart = 0; batchStart < sampleCount; batchStart += 4) {
    const batch = await Promise.all(
      Array.from({ length: 4 }, async (_, offset) => {
        const index = batchStart + offset;
        const page = await browser.newPage({
          baseURL: process.env.PODPOST_BASE_URL ?? "http://127.0.0.1:4173",
        });
        await measureVisibleUpdates(page);
        await page.goto("/");
        const started = Date.now();
        await page.getByLabel("Selecionar arquivo PDF").setInputFiles({
          name: `performance-${index}.pdf`,
          mimeType: "application/pdf",
          buffer: makeThirtyPagePdf(index),
        });
        await expect(
          page.getByRole("heading", { name: "Seu PodPost está pronto" }),
        ).toBeVisible({
          timeout: conversionLimitMs,
        });
        const elapsed = Date.now() - started;
        const samples = await page.evaluate(
          () =>
            (window as typeof window & { __podpostUpdateLatencyMs: number[] })
              .__podpostUpdateLatencyMs,
        );
        await page.close();
        return { elapsed, samples };
      }),
    );
    completionTimes.push(...batch.map((sample) => sample.elapsed));
    updateLatencies.push(...batch.flatMap((sample) => sample.samples));
  }

  expect(completionTimes).toHaveLength(sampleCount);
  expect(percentile95(completionTimes)).toBeLessThanOrEqual(conversionLimitMs);
  expect(updateLatencies.length).toBeGreaterThanOrEqual(sampleCount);
  expect(percentile95(updateLatencies)).toBeLessThanOrEqual(updateLimitMs);
});
