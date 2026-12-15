import { useEffect } from "react";
import { getConversion, subscribeToConversion, type Conversion } from "./api";

const TERMINAL_STATES = new Set(["completed", "failed", "expired"]);

export function useConversionEvents(
  conversion: Conversion,
  onUpdate: (conversion: Conversion) => void,
) {
  useEffect(() => {
    if (TERMINAL_STATES.has(conversion.state)) return;
    let active = true;
    const recover = () => {
      void getConversion(conversion.id)
        .then((latest) => {
          if (active) onUpdate(latest);
        })
        .catch(() => undefined);
    };
    const unsubscribe = subscribeToConversion(conversion, onUpdate, recover);
    return () => {
      active = false;
      unsubscribe();
    };
  }, [conversion, onUpdate]);
}
