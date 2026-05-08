export default function RefundPolicy() {
  return (
    <div className="prose prose-invert max-w-2xl">
      <h1 className="text-2xl font-bold text-white mb-2">Refund Policy</h1>
      <p className="text-gray-400 text-sm mb-8">Last updated: May 2026</p>

      <section className="space-y-6 text-gray-300">
        <div>
          <h2 className="text-lg font-semibold text-white">Automatic Refunds (Platform Errors)</h2>
          <p>
            If a request fails due to a platform-side error (HTTP 500 or timeout), the pre-authorized
            hold on your credits is automatically released within 60 seconds. No action is required
            from you. Your available balance will reflect the release.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-white">Manual Cash-Out Requests</h2>
          <p>To request a cash-out of Platform Credits to M-Pesa:</p>
          <ol className="list-decimal list-inside mt-2 space-y-1">
            <li>Contact support at support@mpesaai.ke with your registered email.</li>
            <li>Complete the KYC identity verification process (national ID required).</li>
            <li>Wait 48 hours after KYC approval for the disbursement window.</li>
            <li>Funds will be sent to your registered M-Pesa number.</li>
          </ol>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-white">What Is Not Refundable</h2>
          <p>The following are not eligible for refund under any circumstances:</p>
          <ul className="list-disc list-inside mt-2 space-y-1">
            <li>Completed API calls where tokens were consumed.</li>
            <li>Outputs containing AI hallucinations or inaccurate information.</li>
            <li>Poor results due to prompt construction by the user.</li>
            <li>Model selection choices made by the user.</li>
          </ul>
        </div>

        <div className="bg-gray-800 border border-yellow-700 rounded-xl p-4 mt-6">
          <p className="text-yellow-400 text-sm font-semibold">Important Notice</p>
          <p className="text-gray-300 text-sm mt-1">
            AI language models produce probabilistic outputs. MpesaAI provides access to these
            models as a utility — we make no warranty about the accuracy, completeness, or
            fitness of any AI-generated content for any purpose.
          </p>
        </div>
      </section>
    </div>
  );
}
