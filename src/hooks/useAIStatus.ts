import { useEffect, useState } from 'react';
import { getAIStatus } from '@/services/aiService';
import type { AICapabilityStatus } from '@/types';

// Returns null while the backend health check is in flight.
export function useAIStatus(): AICapabilityStatus | null {
  const [status, setStatus] = useState<AICapabilityStatus | null>(null);

  useEffect(() => {
    let active = true;
    void getAIStatus().then((s) => {
      if (active) setStatus(s);
    });
    return () => {
      active = false;
    };
  }, []);

  return status;
}
