import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Button, Paper, Stack, Typography } from "@mui/material";

interface Props {
  maxBytes: number;
  disabled?: boolean;
  onFile: (file: File) => void;
}

export function PdfDropzone({ maxBytes, disabled = false, onFile }: Props) {
  const onDrop = useCallback(
    (accepted: File[]) => {
      if (accepted[0]) onFile(accepted[0]);
    },
    [onFile],
  );
  const { getRootProps, getInputProps, isDragActive, fileRejections, open } =
    useDropzone({
      onDrop,
      accept: { "application/pdf": [".pdf"] },
      maxFiles: 1,
      maxSize: maxBytes,
      disabled,
      noClick: true,
      noKeyboard: true,
    });
  const rejection = fileRejections[0]?.errors[0];
  const errorMessage =
    rejection?.code === "file-too-large"
      ? `O arquivo excede o limite de ${formatBytes(maxBytes)}.`
      : rejection
        ? "Selecione um arquivo PDF."
        : undefined;

  return (
    <Paper
      {...getRootProps({
        className: `dropzone${isDragActive ? " dropzone-active" : ""}`,
        role: "region",
        tabIndex: -1,
        "aria-label": "Área para soltar um arquivo PDF",
      })}
      variant="outlined"
    >
      <input {...getInputProps({ "aria-label": "Selecionar arquivo PDF" })} />
      <Stack spacing={1.5} alignItems="center">
        <Typography variant="h2" component="p" fontSize="1.2rem">
          {isDragActive ? "Solte seu PDF aqui" : "Transforme um PDF em áudio"}
        </Typography>
        <Typography color="text.secondary" textAlign="center">
          Arraste um PDF até aqui ou selecione um arquivo no seu dispositivo.
        </Typography>
        <Button variant="contained" onClick={open} disabled={disabled}>
          Escolher PDF
        </Button>
        <Typography variant="caption" color="text.secondary">
          PDFs com texto selecionável · até {formatBytes(maxBytes)}
        </Typography>
        {errorMessage && (
          <Typography role="alert" color="error">
            {errorMessage}
          </Typography>
        )}
      </Stack>
    </Paper>
  );
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.ceil(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(0)} MB`;
}
