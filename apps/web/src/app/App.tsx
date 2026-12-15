import { useEffect, useState } from "react";
import { Alert, CircularProgress, Container } from "@mui/material";
import { UploadPage } from "../features/upload/UploadPage";
import { ConversionStatus } from "../features/conversion/ConversionStatus";
import {
  createConversion,
  getPublicConfiguration,
  type Conversion,
  type PublicConfiguration,
} from "../features/conversion/api";

export default function App() {
  const [configuration, setConfiguration] = useState<PublicConfiguration>();
  const [conversion, setConversion] = useState<Conversion>();
  const [message, setMessage] = useState<string>();
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getPublicConfiguration()
      .then(setConfiguration)
      .catch(() =>
        setMessage(
          "Não foi possível carregar esta instância. Tente novamente mais tarde.",
        ),
      )
      .finally(() => setLoading(false));
  }, []);

  async function submit(file: File) {
    setMessage(undefined);
    setConversion(undefined);
    try {
      setConversion(await createConversion(file));
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Não foi possível enviar o PDF.",
      );
    }
  }

  return (
    <Container maxWidth="md" className="page-shell">
      {loading ? (
        <div className="loading-state" aria-label="Carregando PodPost">
          <CircularProgress />
        </div>
      ) : configuration ? (
        <UploadPage
          configuration={configuration}
          onFile={submit}
          disabled={Boolean(
            conversion &&
            !["completed", "failed", "expired"].includes(conversion.state),
          )}
          error={message}
        >
          {conversion && (
            <ConversionStatus
              conversion={conversion}
              onUpdate={setConversion}
            />
          )}
        </UploadPage>
      ) : (
        <Alert severity="error" role="alert">
          {message}
        </Alert>
      )}
    </Container>
  );
}
