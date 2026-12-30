import type { ApiMode, WsVerificationMessage } from '../types/api';
import type { DemoScenarioId } from '../types/verdict';
import { mockApi } from './mockApi';

export type WsConnectionState = 'idle' | 'connecting' | 'connected' | 'reconnecting' | 'closed' | 'error';

export interface VerificationSocketCallbacks {
  onStateChange?: (state: WsConnectionState) => void;
  onMessage?: (msg: WsVerificationMessage) => void;
  onError?: (reason: string) => void;
}

export class VerificationWebSocketClient {
  private socket: WebSocket | null = null;
  private timers: number[] = [];
  private closedManually = false;

  connect(
    mode: ApiMode,
    sessionId: string,
    scenario: DemoScenarioId,
    callbacks: VerificationSocketCallbacks
  ): void {
    this.disconnect();
    this.closedManually = false;
    callbacks.onStateChange?.('connecting');

    if (mode === 'mock') {
      const connectTimer = window.setTimeout(() => {
        if (this.closedManually) return;
        callbacks.onStateChange?.('connected');
        const sequence = mockApi.buildMockWsSequence(sessionId, scenario);
        sequence.forEach((msg, index) => {
          const t = window.setTimeout(() => {
            if (this.closedManually) return;
            callbacks.onMessage?.({ ...msg, timestamp: new Date().toISOString() });
          }, (index + 1) * 1800);
          this.timers.push(t);
        });
      }, 450);
      this.timers.push(connectTimer);
      return;
    }

    const baseWs = (import.meta.env.VITE_WS_BASE_URL as string | undefined)?.trim();
    if (!baseWs) {
      callbacks.onStateChange?.('error');
      callbacks.onError?.('WebSocket endpoint (VITE_WS_BASE_URL) is not configured.');
      return;
    }

    try {
      const url = `${baseWs.replace(/\/$/, '')}/ws/verify?sessionId=${encodeURIComponent(sessionId)}`;
      const ws = new WebSocket(url);
      this.socket = ws;

      ws.onopen = () => {
        callbacks.onStateChange?.('connected');
      };

      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data) as WsVerificationMessage;
          callbacks.onMessage?.(parsed);
        } catch {
          callbacks.onError?.('Received malformed real-time update payload.');
        }
      };

      ws.onerror = () => {
        callbacks.onStateChange?.('error');
        callbacks.onError?.('Real-time WebSocket connection failed. Please retry.');
      };

      ws.onclose = () => {
        if (!this.closedManually) {
          callbacks.onStateChange?.('closed');
        }
      };
    } catch {
      callbacks.onStateChange?.('error');
      callbacks.onError?.('Could not initialize WebSocket connection.');
    }
  }

  disconnect(): void {
    this.closedManually = true;
    this.timers.forEach((t) => window.clearTimeout(t));
    this.timers = [];
    if (this.socket) {
      try {
        this.socket.close();
      } catch {
        // Ignore close errors during teardown
      }
      this.socket = null;
    }
  }
}
