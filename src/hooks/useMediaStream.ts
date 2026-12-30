import { useCallback, useEffect, useRef, useState } from 'react';

export type MediaPermissionState =
  | 'idle'
  | 'requesting'
  | 'granted'
  | 'denied'
  | 'unavailable'
  | 'stopped';

interface UseMediaStreamReturn {
  stream: MediaStream | null;
  videoRef: React.RefObject<HTMLVideoElement | null>;
  permissionState: MediaPermissionState;
  errorMessage: string | null;
  cameraActive: boolean;
  micActive: boolean;
  audioLevel: number;
  requestMedia: () => Promise<boolean>;
  stopStream: () => void;
  toggleCamera: () => void;
  toggleMic: () => void;
}

/**
 * Manages live webcam and microphone streams strictly in memory.
 * Never persists raw frames or audio recordings in browser storage.
 * Automatically stops all media tracks on unmount.
 */
export function useMediaStream(): UseMediaStreamReturn {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  const [stream, setStream] = useState<MediaStream | null>(null);
  const [permissionState, setPermissionState] = useState<MediaPermissionState>('idle');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [micActive, setMicActive] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);

  const cleanupAudioMeter = useCallback(() => {
    if (rafRef.current !== null) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setAudioLevel(0);
  }, []);

  const stopStream = useCallback(() => {
    cleanupAudioMeter();
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => {
        track.stop();
      });
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setStream(null);
    setCameraActive(false);
    setMicActive(false);
    setPermissionState((prev) => (prev === 'idle' ? 'idle' : 'stopped'));
  }, [cleanupAudioMeter]);

  const startAudioMeter = useCallback((mediaStream: MediaStream) => {
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx || mediaStream.getAudioTracks().length === 0) return;

      const ctx = new AudioCtx();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(mediaStream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const update = () => {
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) {
          sum += dataArray[i];
        }
        const avg = sum / dataArray.length;
        setAudioLevel(Math.min(100, Math.round((avg / 96) * 100)));
        rafRef.current = window.requestAnimationFrame(update);
      };
      update();
    } catch {
      // Non-fatal: continue without audio meter if Web Audio is blocked
    }
  }, []);

  const requestMedia = useCallback(async (): Promise<boolean> => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setPermissionState('unavailable');
      setErrorMessage('This browser does not expose camera and microphone capture APIs.');
      return false;
    }

    stopStream();
    setPermissionState('requesting');
    setErrorMessage(null);

    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
        audio: true,
      });

      streamRef.current = mediaStream;
      setStream(mediaStream);
      setCameraActive(mediaStream.getVideoTracks().some((t) => t.enabled));
      setMicActive(mediaStream.getAudioTracks().some((t) => t.enabled));
      setPermissionState('granted');

      if (videoRef.current) {
        videoRef.current.srcObject = mediaStream;
        await videoRef.current.play().catch(() => {});
      }

      startAudioMeter(mediaStream);
      return true;
    } catch (err) {
      if (err instanceof DOMException && (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError')) {
        setPermissionState('denied');
        setErrorMessage('Camera or microphone permission was denied. Allow access to continue, or use the non-biometric fallback.');
      } else if (err instanceof DOMException && (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError')) {
        setPermissionState('unavailable');
        setErrorMessage('No webcam or microphone was detected on this device.');
      } else {
        setPermissionState('unavailable');
        setErrorMessage('Could not access camera or microphone. Check device permissions or try again.');
      }
      return false;
    }
  }, [startAudioMeter, stopStream]);

  useEffect(() => {
    if (stream && videoRef.current && videoRef.current.srcObject !== stream) {
      videoRef.current.srcObject = stream;
      videoRef.current.play().catch(() => {});
    }
  }, [stream]);

  const toggleCamera = useCallback(() => {
    if (!streamRef.current) return;
    const tracks = streamRef.current.getVideoTracks();
    const next = !tracks.some((t) => t.enabled);
    tracks.forEach((t) => {
      t.enabled = next;
    });
    setCameraActive(next);
  }, []);

  const toggleMic = useCallback(() => {
    if (!streamRef.current) return;
    const tracks = streamRef.current.getAudioTracks();
    const next = !tracks.some((t) => t.enabled);
    tracks.forEach((t) => {
      t.enabled = next;
    });
    setMicActive(next);
  }, []);

  useEffect(() => {
    return () => {
      stopStream();
    };
  }, [stopStream]);

  return {
    stream,
    videoRef,
    permissionState,
    errorMessage,
    cameraActive,
    micActive,
    audioLevel,
    requestMedia,
    stopStream,
    toggleCamera,
    toggleMic,
  };
}
