import { useEffect, useState } from "react";

const DEFAULT_API_BASE_URL = "http://localhost:8000";

export interface StatusPayload {
  status: string;
  app?: string;
  environment?: string;
}

export function useServerStatus() {
  const [statusPayload, setStatusPayload] = useState<StatusPayload | undefined>();
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | undefined>();

  useEffect(() => {
    const controller = new AbortController();

    async function fetchStatus() {
      try {
        const baseUrl = import.meta.env.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL;
        const response = await fetch(`${baseUrl.replace(/\/$/, "")}/status`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error(`Status request failed with code ${response.status}`);
        }
        const payload = (await response.json()) as StatusPayload;
        setStatusPayload(payload);
      } catch (err) {
        if ((err as Error).name === "AbortError") {
          return;
        }
        setError(err as Error);
      } finally {
        setIsLoading(false);
      }
    }

    fetchStatus();

    return () => controller.abort();
  }, []);

  return { statusPayload, isLoading, error } as const;
}
