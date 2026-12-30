import { useCallback, useEffect, useRef, useState } from 'react';
import type { ApiMode, WsVerificationMessage } from '../types/api';
import type { DemoScenarioId } from '../types/verdict';
import { VerificationWebSocketClient, type WsConnectionState } from '../services/websocket';

export function useWebSocket() {
  const clientRef = useRef<VerificationWebSocketClient | null>(null);
  const [connectionState, setConnectionState] = useState<WsConnectionState>('idle');
  const [lastMessage, setLastMessage] = useState<WsVerificationMessage | null>(null);
  const [wsError, setWsError] = useState<string | null>(null);

  const connect = useCallback(
    (
      mode: ApiMode,
      sessionId: string,
      scenario: DemoScenarioId,
      onMessage?: (msg: WsVerificationMessage) => void
    ) => {
      if (!clientRef.current) {
        clientRef.current = new VerificationWebSocketClient();
      }
      setWsError(null);
      clientRef.current.connect(mode, sessionId, scenario, {
        onStateChange: (nextState) => setConnectionState(nextState),
        onMessage: (msg) => {
          setLastMessage(msg);
          onMessage?.(msg);
        },
        onError: (reason) => setWsError(reason),
      });
    },
    []
  );

  const disconnect = useCallback(() => {
    clientRef.current?.disconnect();
    setConnectionState('closed');
  }, []);

  useEffect(() => {
    return () => {
      clientRef.current?.disconnect();
    };
  }, []);

  return {
    connectionState,
    lastMessage,
    wsError,
    connect,
    disconnect,
  };
}
