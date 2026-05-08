"use client";
import { useState } from "react";

export function ApiKeyDisplay({ apiKey }: { apiKey: string | null }) {
  const [copied, setCopied] = useState(false);

  const maskedKey = apiKey ? `${apiKey.slice(0, 8)}${"*".repeat(20)}` : "••••••••••••••••••••••••••••";

  const copy = () => {
    if (!apiKey) return;
    navigator.clipboard.writeText(apiKey);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 space-y-3">
      <h2 className="font-semibold text-white">Your API Key</h2>
      {apiKey ? (
        <p className="text-xs text-yellow-400">This is your key. Copy it now — it will be masked after this session.</p>
      ) : (
        <p className="text-xs text-gray-400">Your key is masked for security. Log out and back in to regenerate.</p>
      )}
      <div className="flex items-center gap-3">
        <code className="flex-1 bg-gray-900 border border-gray-600 rounded-lg px-4 py-2 text-sm font-mono text-green-300 truncate">
          {apiKey ?? maskedKey}
        </code>
        <button
          onClick={copy}
          className="bg-gray-700 hover:bg-gray-600 text-white text-xs px-3 py-2 rounded-lg transition-colors whitespace-nowrap"
        >
          {copied ? "Copied!" : "Copy"}
        </button>
      </div>
    </div>
  );
}
