import { useCallback, useEffect, useState } from "react";

export interface CameraDevice {
  readonly deviceId: string;
  readonly label: string;
}
export interface UseCameraDevicesResult {
  readonly devices: readonly CameraDevice[];
  readonly isLoading: boolean;
  readonly error: string | null;
  readonly refreshDevices: () => Promise<void>;
}

export function useCameraDevices(): UseCameraDevicesResult {
  const [devices, setDevices] = useState<readonly CameraDevice[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // Passive discovery never opens a camera. A user-triggered refresh can request
  // permission for device names, and releases the short probe stream immediately.
  const enumerate = useCallback(async (requestPermission = false) => {
    setIsLoading(true); setError(null);
    try {
      if (!navigator.mediaDevices?.enumerateDevices) {
        setDevices([]); setError("Camera discovery needs a secure browser context."); return;
      }
      if (requestPermission) {
        const probe = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        try { /* Permission has been granted; labels can now be enumerated. */ }
        finally { probe.getTracks().forEach(track => track.stop()); }
      }
      const all = await navigator.mediaDevices.enumerateDevices();
      const video = all.filter(d => d.kind === "videoinput" && d.deviceId)
        .map(d => ({ deviceId: d.deviceId, label: d.label || `Camera ${d.deviceId.slice(0, 8)}` }));
      setDevices(video);
      if (video.length === 0) setError("No camera discovered. Use Refresh devices to grant access.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to enumerate devices");
      setDevices([]);
    } finally { setIsLoading(false); }
  }, []);
  useEffect(() => {
    void enumerate();
    const change = () => { void enumerate(); };
    navigator.mediaDevices?.addEventListener("devicechange", change);
    return () => navigator.mediaDevices?.removeEventListener("devicechange", change);
  }, [enumerate]);
  const refreshDevices = useCallback(() => enumerate(true), [enumerate]);
  return { devices, isLoading, error, refreshDevices };
}
