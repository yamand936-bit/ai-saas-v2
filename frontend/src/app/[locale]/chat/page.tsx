"use client";

import { useState } from "react";
import Sidebar from "@/components/Sidebar";
import { streamChat } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import api from "@/lib/api";

type Message = { role: "user" | "bot"; content: string };

export default function ChatPage({ params: { locale } }: { params: { locale: string } }) {
  const [messages, setMessages]   = useState<Message[]>([]);
  const [input, setInput]         = useState("");
  const [convId, setConvId]       = useState<string | null>(null);
  const [error, setError]         = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);

  const userId     = useAuthStore((s) => s.userId);
  const businessId = useAuthStore((s) => s.businessId);
  const apiKey     = useAuthStore((s) => s.apiKey);

  const startConv = async () => {
    setError(null);
    if (!userId) {
      setError("User not identified. Please log out and log in again.");
      return;
    }
    if (!businessId) {
      setError("No business associated with your account. Please contact your administrator.");
      return;
    }
    if (!apiKey) {
      setError("No API key found. Please ask your administrator to rotate the API key and provide it.");
      return;
    }
    try {
      const res = await api.post("/chat/conversations", {
        business_id: businessId,
        user_id: userId,
        title: "New Chat",
      });
      setConvId(res.data.id);
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : "Failed to start conversation. Please try again.",
      );
    }
  };

  const sendMessage = async () => {
    if (!input.trim() || !convId || streaming) return;
    const userMsg = input.trim();
    setInput("");
    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: userMsg }]);
    setMessages((prev) => [...prev, { role: "bot", content: "" }]);
    setStreaming(true);

    try {
      await streamChat(convId, userMsg, (chunk) => {
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            ...updated[updated.length - 1],
            content: updated[updated.length - 1].content + chunk,
          };
          return updated;
        });
      });
    } catch (err: any) {
      setError("Streaming failed. Please try again.");
      // Remove the empty bot placeholder
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setStreaming(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="flex h-screen bg-slate-900">
      <Sidebar locale={locale} />
      <main className="flex-1 flex flex-col items-center justify-between p-6 h-full overflow-hidden">
        {error && (
          <div className="w-full max-w-3xl mb-2 p-3 bg-red-900/40 text-red-400 rounded text-sm">
            {error}
          </div>
        )}

        <div className="w-full max-w-3xl flex-1 overflow-y-auto space-y-4 mb-4 pr-2">
          {!convId && !error && (
            <div className="text-center mt-20">
              <button
                onClick={startConv}
                className="px-6 py-3 bg-blue-600 rounded font-bold hover:bg-blue-500"
              >
                Start Conversation
              </button>
            </div>
          )}

          {messages.map((m, i) => (
            <div
              key={i}
              className={`p-4 rounded-xl ${
                m.role === "user"
                  ? "bg-blue-600 ml-auto max-w-[80%]"
                  : "bg-slate-800 mr-auto max-w-[80%]"
              }`}
            >
              <span className="font-bold block mb-1">
                {m.role === "user" ? "You" : "AI"}
              </span>
              <div className="whitespace-pre-wrap">
                {m.content}
                {m.role === "bot" && streaming && i === messages.length - 1 && (
                  <span className="inline-block w-2 h-4 bg-slate-400 animate-pulse ml-1 align-middle" />
                )}
              </div>
            </div>
          ))}
        </div>

        {convId && (
          <div className="w-full max-w-3xl flex gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              className="flex-1 p-4 rounded bg-slate-800 border border-slate-700 outline-none focus:border-blue-500"
              placeholder="Message… (Enter to send)"
              disabled={streaming}
            />
            <button
              onClick={sendMessage}
              disabled={streaming || !input.trim()}
              className="px-6 bg-blue-600 font-bold rounded hover:bg-blue-500 disabled:opacity-50"
            >
              {streaming ? "…" : "Send"}
            </button>
          </div>
        )}
      </main>
    </div>
  );
}
