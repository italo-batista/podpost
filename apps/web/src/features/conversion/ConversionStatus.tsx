import { useCallback } from "react";
import {
  Alert,
  Button,
  LinearProgress,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { useConversionEvents } from "./useConversionEvents";
import type { Conversion } from "./api";

const labels: Record<Conversion["state"], string> = {
  queued: "Na fila",
  processing: "Preparando seu áudio",
  completed: "Seu PodPost está pronto",
  failed: "Não foi possível concluir",
  expired: "O prazo para download terminou",
};

interface Props {
  conversion: Conversion;
  onUpdate: (conversion: Conversion) => void;
}

export function ConversionStatus({ conversion, onUpdate }: Props) {
  const handleUpdate = useCallback(
    (latest: Conversion) => onUpdate(latest),
    [onUpdate],
  );
  useConversionEvents(conversion, handleUpdate);

  return (
    <Paper className="status-card" elevation={0} aria-live="polite">
      <Stack spacing={2}>
        <div>
          <Typography variant="overline" color="text.secondary">
            Status da conversão
          </Typography>
          <Typography variant="h2" component="h2" fontSize="1.5rem">
            {labels[conversion.state]}
          </Typography>
          {conversion.state === "processing" && (
            <Typography color="text.secondary">
              {conversion.stage ?? "Processando documento"}
            </Typography>
          )}
        </div>
        {(conversion.state === "queued" ||
          conversion.state === "processing") && (
          <LinearProgress
            variant={
              conversion.progress_percent == null
                ? "indeterminate"
                : "determinate"
            }
            value={conversion.progress_percent ?? undefined}
            aria-label="Progresso da conversão"
          />
        )}
        {conversion.failure && (
          <Alert severity="error">{conversion.failure.message}</Alert>
        )}
        {conversion.state === "completed" && conversion.audio_url && (
          <Button
            variant="contained"
            color="secondary"
            component="a"
            href={conversion.audio_url}
            download="podpost.mp3"
            fullWidth
          >
            Baixar áudio MP3
          </Button>
        )}
      </Stack>
    </Paper>
  );
}
