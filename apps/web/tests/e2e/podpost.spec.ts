import { expect, test, type Page } from "@playwright/test";

const pendingConversion = {
  id: "c".repeat(43),
  state: "queued",
  stage: "queued",
  progress_percent: 0,
  created_at: "2026-12-14T10:00:00Z",
  updated_at: "2026-12-14T10:00:00Z",
  expires_at: "2026-12-14T11:00:00Z",
  failure: null,
  events_url: `/api/v1/conversions/${"c".repeat(43)}/events`,
  audio_url: null,
};

const configuration = {
  max_upload_bytes: 20 * 1024 * 1024,
  providers: ["Voz de teste"],
  privacy_policy_url: "https://example.com/privacy",
};

async function preparePage(page: Page) {
  await page.route("**/api/v1/config", (route) =>
    route.fulfill({ json: configuration }),
  );
}

async function selectPdf(
  page: Page,
  buffer = Buffer.from("%PDF-1.4 test fixture"),
) {
  await page.getByLabel("Selecionar arquivo PDF").setInputFiles({
    name: "sample.pdf",
    mimeType: "application/pdf",
    buffer,
  });
}

test("downloads audio only after the conversion completes", async ({
  page,
}) => {
  await preparePage(page);
  await page.route("**/api/v1/conversions", (route) =>
    route.fulfill({ status: 202, json: pendingConversion }),
  );
  const completed = {
    ...pendingConversion,
    state: "completed",
    stage: "completed",
    progress_percent: 100,
    audio_url: `/api/v1/conversions/${pendingConversion.id}/audio`,
  };
  await page.route("**/events", (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body: `event: conversion\ndata: ${JSON.stringify(completed)}\n\n`,
    }),
  );
  await page.route(`**/api/v1/conversions/${pendingConversion.id}`, (route) =>
    route.fulfill({ json: completed }),
  );
  await page.goto("/");
  await selectPdf(page);
  await expect(
    page.getByRole("heading", { name: "Seu PodPost está pronto" }),
  ).toBeVisible();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("link", { name: "Baixar áudio MP3" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("podpost.mp3");
  const stream = await download.createReadStream();
  if (!stream) throw new Error("The audio download did not produce a file.");
  const chunks: Buffer[] = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  expect(Buffer.concat(chunks).toString()).toBe("ID3fixture");
});

test("shows a safe actionable error for an incompatible PDF", async ({
  page,
}) => {
  await preparePage(page);
  await page.route("**/api/v1/conversions", (route) =>
    route.fulfill({
      status: 415,
      json: {
        code: "unsupported_pdf",
        message: "Envie um PDF válido e sem senha.",
      },
    }),
  );
  await page.goto("/");
  await selectPdf(page);
  await expect(page.getByRole("alert")).toHaveText(
    "Envie um PDF válido e sem senha.",
  );
});

test("shows a provider failure without offering a download", async ({
  page,
}) => {
  await preparePage(page);
  await page.route("**/api/v1/conversions", (route) =>
    route.fulfill({ status: 202, json: pendingConversion }),
  );
  const failed = {
    ...pendingConversion,
    state: "failed",
    stage: "failed",
    failure: {
      code: "provider_unavailable",
      message:
        "O serviço de áudio está temporariamente indisponível. Tente novamente.",
    },
  };
  await page.route("**/events", (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body: `event: conversion\ndata: ${JSON.stringify(failed)}\n\n`,
    }),
  );
  await page.route(`**/api/v1/conversions/${pendingConversion.id}`, (route) =>
    route.fulfill({ json: failed }),
  );
  await page.goto("/");
  await selectPdf(page);
  await expect(page.getByRole("alert")).toContainText(
    "temporariamente indisponível",
  );
  await expect(
    page.getByRole("link", { name: "Baixar áudio MP3" }),
  ).toHaveCount(0);
});

test("does not offer an expired audio artifact", async ({ page }) => {
  await preparePage(page);
  await page.route("**/api/v1/conversions", (route) =>
    route.fulfill({ status: 202, json: pendingConversion }),
  );
  const expired = { ...pendingConversion, state: "expired", stage: "expired" };
  await page.route("**/events", (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body: `event: conversion\ndata: ${JSON.stringify(expired)}\n\n`,
    }),
  );
  await page.route(`**/api/v1/conversions/${pendingConversion.id}`, (route) =>
    route.fulfill({ json: expired }),
  );
  await page.goto("/");
  await selectPdf(page);
  await expect(
    page.getByRole("heading", { name: "O prazo para download terminou" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Baixar áudio MP3" }),
  ).toHaveCount(0);
});

test("keeps independently configured deployments isolated by host", async ({
  browser,
}) => {
  const firstContext = await browser.newContext({
    baseURL: "http://127.0.0.1:4173",
  });
  const secondContext = await browser.newContext({
    baseURL: "http://localhost:4173",
  });
  const first = await firstContext.newPage();
  const second = await secondContext.newPage();
  const firstConversionId = "a".repeat(43);
  const secondConversionId = "b".repeat(43);
  const firstConversion = {
    ...pendingConversion,
    id: firstConversionId,
    events_url: `/api/v1/conversions/${firstConversionId}/events`,
    audio_url: `/api/v1/conversions/${firstConversionId}/audio`,
  };
  const secondConversion = {
    ...pendingConversion,
    id: secondConversionId,
    events_url: `/api/v1/conversions/${secondConversionId}/events`,
    audio_url: `/api/v1/conversions/${secondConversionId}/audio`,
  };
  const completed = (conversion: typeof firstConversion) => ({
    ...conversion,
    state: "completed",
    stage: "completed",
    progress_percent: 100,
  });
  await firstContext.route("**/api/v1/config", (route) =>
    route.fulfill({ json: { ...configuration, providers: ["Provider One"] } }),
  );
  await secondContext.route("**/api/v1/config", (route) =>
    route.fulfill({ json: { ...configuration, providers: ["Provider Two"] } }),
  );
  await firstContext.route("**/api/v1/conversions", (route) =>
    route.fulfill({ status: 202, json: firstConversion }),
  );
  await secondContext.route("**/api/v1/conversions", (route) =>
    route.fulfill({ status: 202, json: secondConversion }),
  );
  await firstContext.route("**/events", (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body: `event: conversion\ndata: ${JSON.stringify(completed(firstConversion))}\n\n`,
    }),
  );
  await secondContext.route("**/events", (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body: `event: conversion\ndata: ${JSON.stringify(completed(secondConversion))}\n\n`,
    }),
  );
  await firstContext.route(
    `**/api/v1/conversions/${firstConversionId}`,
    (route) => route.fulfill({ json: completed(firstConversion) }),
  );
  await secondContext.route(
    `**/api/v1/conversions/${secondConversionId}`,
    (route) => route.fulfill({ json: completed(secondConversion) }),
  );
  await Promise.all([first.goto("/"), second.goto("/")]);
  await expect(first.getByText(/Provider One/)).toBeVisible();
  await expect(second.getByText(/Provider Two/)).toBeVisible();
  await Promise.all([selectPdf(first), selectPdf(second)]);
  await Promise.all([
    expect(
      first.getByRole("heading", { name: "Seu PodPost está pronto" }),
    ).toBeVisible(),
    expect(
      second.getByRole("heading", { name: "Seu PodPost está pronto" }),
    ).toBeVisible(),
  ]);
  await expect(
    first.getByRole("link", { name: "Baixar áudio MP3" }),
  ).toHaveAttribute("href", firstConversion.audio_url);
  await expect(
    second.getByRole("link", { name: "Baixar áudio MP3" }),
  ).toHaveAttribute("href", secondConversion.audio_url);
  expect(firstConversion.id).not.toBe(secondConversion.id);
  await firstContext.close();
  await secondContext.close();
});
