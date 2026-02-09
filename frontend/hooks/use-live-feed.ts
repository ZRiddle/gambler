"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { wsClient } from "@/lib/websocket";
import { USE_MOCK } from "@/lib/api";
import { mockLiveFeedMessages } from "@/lib/mock-data";
import type { LiveFeedMessage } from "@/lib/types";

export function useLiveFeed(maxMessages = 50) {
  const [messages, setMessages] = useState<LiveFeedMessage[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const initialized = useRef(false);

  useEffect(() => {
    if (USE_MOCK) {
      if (!initialized.current) {
        setMessages(mockLiveFeedMessages);
        setIsConnected(true);
        initialized.current = true;
      }
      return;
    }

    wsClient.connect();
    const unsubMsg = wsClient.onMessage((msg) => {
      setMessages((prev) => [msg, ...prev].slice(0, maxMessages));
    });
    const unsubStatus = wsClient.onStatus(setIsConnected);

    return () => {
      unsubMsg();
      unsubStatus();
      wsClient.disconnect();
    };
  }, [maxMessages]);

  const clearMessages = useCallback(() => setMessages([]), []);

  return { messages, isConnected, clearMessages };
}
