"use client";

import { useCallback, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import type { DomainsResponse } from "@/lib/api-types";

export type DomainsState = {
  status: "loading" | "ready" | "error";
  domains: DomainsResponse["domains"];
  corpusAsOf: string | null;
  retry: () => void;
};

// GET /v1/domains is public: it feeds both the filter and the header date.
export function useDomains(): DomainsState {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<Omit<DomainsState, "retry">>({
    status: "loading",
    domains: [],
    corpusAsOf: null,
  });

  useEffect(() => {
    let active = true;
    setState((previous) => ({ ...previous, status: "loading" }));
    apiFetch<DomainsResponse>("/v1/domains")
      .then((data) => {
        if (!active) return;
        setState({
          status: "ready",
          domains: data.domains,
          corpusAsOf: data.corpus_as_of ?? null,
        });
      })
      .catch(() => {
        if (!active) return;
        setState({ status: "error", domains: [], corpusAsOf: null });
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  return { ...state, retry };
}
