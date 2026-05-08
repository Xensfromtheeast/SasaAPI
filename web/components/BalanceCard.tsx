"use client";
import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";

interface Balance {
  available_kes: number;
  reserved_kes: number;
}

export function BalanceCard({ apiKey }: { apiKey: string | null }) {
  const [balance, setBalance] = useState<Balance | null>(null);

  useEffect(() => {
    if (!apiKey) return;
    const fetchBalance = () =>
      fetch("/api/dashboard/balance", {
        headers: { Authorization: `Bearer ${apiKey}` },
      })
        .then((r) => r.json())
        .then(setBalance)
        .catch(() => {});

    fetchBalance();
    const id = setInterval(fetchBalance, 10_000);
    return () => clearInterval(id);
  }, [apiKey]);

  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="bg-gray-800 rounded-xl p-5 border border-gray-700">
        <p className="text-xs text-gray-400 mb-1 uppercase tracking-wide">Available Balance</p>
        <p className="text-2xl font-bold text-green-400">
          KES {balance ? balance.available_kes.toFixed(2) : "—"}
        </p>
      </div>
      <div className="bg-gray-800 rounded-xl p-5 border border-gray-700">
        <p className="text-xs text-gray-400 mb-1 uppercase tracking-wide">Reserved Balance</p>
        <p className="text-2xl font-bold text-yellow-400">
          KES {balance ? balance.reserved_kes.toFixed(2) : "—"}
        </p>
        <p className="text-xs text-gray-500 mt-1">Active holds from in-flight requests</p>
      </div>
    </div>
  );
}
