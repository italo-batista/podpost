import type { ReactNode } from "react";
import { Alert, Link, Paper, Stack, Typography } from "@mui/material";
import { PdfDropzone } from "./PdfDropzone";
import type { PublicConfiguration } from "../conversion/api";

interface Props {
  configuration: PublicConfiguration;
  onFile: (file: File) => void;
  disabled?: boolean;
  error?: string;
  children?: ReactNode;
}

export function UploadPage({
  configuration,
  onFile,
  disabled,
  error,
  children,
}: Props) {
  return (
    <main>
      <header className="brand-header">
        <div className="brand-mark" aria-hidden="true">
          P
        </div>
        <Typography variant="h1" component="p" fontSize="1.25rem">
          PodPost
        </Typography>
      </header>
      <section className="hero">
        <Typography variant="overline" color="primary.main">
          Seu texto, em movimento
        </Typography>
        <Typography variant="h1" component="h1">
          Ouça o que você lê.
        </Typography>
        <Typography color="text.secondary" className="intro-copy">
          Envie um PDF com texto selecionável e receba um áudio para ouvir onde
          quiser.
        </Typography>
      </section>
      <Stack spacing={2.5}>
        <Paper className="privacy-card" elevation={0}>
          <Typography fontWeight={650}>Privacidade antes de enviar</Typography>
          <Typography color="text.secondary">
            {configuration.providers.length > 0
              ? `Seu documento será processado por: ${configuration.providers.join(", ")}.`
              : "Este documento será processado por provedores configurados pelo operador."}
          </Typography>
          <Link
            href={configuration.privacy_policy_url}
            target="_blank"
            rel="noreferrer"
          >
            Consulte a política de privacidade
          </Link>
        </Paper>
        {error && (
          <Alert severity="error" role="alert">
            {error}
          </Alert>
        )}
        <PdfDropzone
          maxBytes={configuration.max_upload_bytes}
          disabled={disabled}
          onFile={onFile}
        />
        {children}
      </Stack>
      <footer>
        <Typography variant="caption" color="text.secondary">
          Seus arquivos são temporários e ficam disponíveis somente durante o
          prazo de download da instância.
        </Typography>
      </footer>
    </main>
  );
}
