"use client";
import { useState } from "react";

type Status = "idle" | "pending" | "confirmed" | "failed" | "timeout";

export function StkPushForm({ apiKey }: { apiKey: string | null }) {
  const [phone, setPhone] = useState("");
  const [amount, setAmount] = useState("");
  const [status, setStatus] = useState<Status>("idle");
  const [message, setMessage] = useState("");

  const submit = async () => {
    if (!apiKey) return;
    setStatus("pending");
    setMessage("Check your phone for the M-Pesa prompt…");

    try {
      const initResp = await fetch("/api/billing/initiate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${apiKey}`,
        },
        body: JSON.stringify({ phone, amount: Number(amount) }),
      });
      if (!initResp.ok) {
        const err = await initResp.json();
        setStatus("failed");
        setMessage(err.detail ?? "Failed to initiate payment");
        return;
      }
      const { checkout_request_id } = await initResp.json();

      // Poll every 3s for up to 2 minutes
      const deadline = Date.now() + 120_000;
      const poll = setInterval(async () => {
        if (Date.now() > deadline) {
          clearInterval(poll);
          setStatus("timeout");
          setMessage("Payment timed out. Please try again.");
          return;
        }
        const r = await fetch(`/api/billing/status/${checkout_request_id}`, {
          headers: { Authorization: `Bearer ${apiKey}` },
        });
        const { status: s } = await r.json();
        if (s === "CONFIRMED") {
          clearInterval(poll);
          setStatus("confirmed");
          setMessage("Top-up successful! Your balance has been updated.");
        } else if (s === "FAILED") {
          clearInterval(poll);
          setStatus("failed");
          setMessage("Payment was not completed.");
        }
      }, 3_000);
    } catch {
      setStatus("failed");
      setMessage("Network error. Please try again.");
    }
  };

  return (
    <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 space-y-4">
      <h2 className="font-semibold text-white">Top Up via M-Pesa</h2>
      <input
        className="w-full bg-gray-900 border border-gray-600 rounded-lg px-4 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-green-500"
        placeholder="2547XXXXXXXX"
        value={phone}
        onChange={(e) => setPhone(e.target.value)}
        disabled={status === "pending"}
      />
      <input
        className="w-full bg-gray-900 border border-gray-600 rounded-lg px-4 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-green-500"
        placeholder="Amount (KES, min 10)"
        type="number"
        min={10}
        value={amount}
        onChange={(e) => setAmount(e.target.value)}
        disabled={status === "pending"}
      />
      <button
        onClick={submit}
        disabled={status === "pending" || !phone || !amount}
        className="w-full bg-green-600 hover:bg-green-500 disabled:opacity-50 text-white font-semibold py-2 rounded-lg transition-colors"
      >
        {status === "pending" ? "Waiting for payment…" : "Send STK Push"}
      </button>
      {message && (
        <p
          className={`text-sm ${
            status === "confirmed" ? "text-green-400" : status === "failed" || status === "timeout" ? "text-red-400" : "text-gray-400"
          }`}
        >
          {message}
        </p>
      )}
    </div>
  );
}
