export default function TermsOfService() {
  return (
    <div className="prose prose-invert max-w-2xl">
      <h1 className="text-2xl font-bold text-white mb-2">Terms of Service</h1>
      <p className="text-gray-400 text-sm mb-8">Last updated: May 2026</p>

      <section className="space-y-6 text-gray-300">
        <div>
          <h2 className="text-lg font-semibold text-white">1. Platform Credits</h2>
          <p>
            When you purchase credits on MpesaAI, you are buying <strong>Platform Credits</strong> —
            units of compute access on our platform. Platform Credits are not a guarantee of any
            particular AI output, response quality, or model availability. All purchases are for
            credits only, not for specific results.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-white">2. Automatic Refunds</h2>
          <p>
            Automatic refunds are issued <strong>only</strong> in the following cases:
          </p>
          <ul className="list-disc list-inside mt-2 space-y-1">
            <li>A platform-side timeout where no response was delivered.</li>
            <li>An HTTP 500 Internal Server Error originating from our platform.</li>
          </ul>
          <p className="mt-2">
            In these cases, the reserved hold will be automatically released within 60 seconds by
            our Reaper process. No manual request is required.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-white">3. Non-Refundable Usage</h2>
          <p>
            The following are <strong>strictly non-refundable</strong>:
          </p>
          <ul className="list-disc list-inside mt-2 space-y-1">
            <li>AI-generated responses containing hallucinations, inaccuracies, or unexpected content.</li>
            <li>Poor output quality resulting from user prompt construction.</li>
            <li>Model behavior not meeting user expectations.</li>
            <li>Completed API calls where tokens were consumed, regardless of output quality.</li>
          </ul>
          <p className="mt-2 text-yellow-400 text-sm">
            AI outputs are probabilistic and non-deterministic. You acknowledge this when using the platform.
          </p>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-white">4. Cash-Out Refunds</h2>
          <p>
            Requests to convert Platform Credits back to M-Pesa cash are subject to:
          </p>
          <ul className="list-disc list-inside mt-2 space-y-1">
            <li>Manual KYC (Know Your Customer) identity verification.</li>
            <li>A mandatory 48-hour cooling period after KYC approval before funds are disbursed.</li>
            <li>A processing fee may apply.</li>
          </ul>
        </div>

        <div>
          <h2 className="text-lg font-semibold text-white">5. Platform Availability</h2>
          <p>
            We do not guarantee 100% uptime. Scheduled and unscheduled maintenance may occur.
            Platform Credits do not expire, and your balance is preserved across downtime periods.
          </p>
        </div>
      </section>
    </div>
  );
}
