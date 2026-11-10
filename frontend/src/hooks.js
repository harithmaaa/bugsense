import { useCallback, useEffect, useState } from "react";

/**
 * Load data from the API when the page opens.
 * Returns { data, error, loading, reload }.
 */
export function useApi(load, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    load()
      .then((data) => {
        if (!cancelled) setState({ data, error: null, loading: false });
      })
      .catch((error) => {
        if (!cancelled) setState({ data: null, error, loading: false });
      });
    return () => {
      cancelled = true;
    };
  }, deps);

  useEffect(run, [run]);

  return { ...state, reload: run };
}