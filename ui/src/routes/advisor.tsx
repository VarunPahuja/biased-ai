import { createFileRoute } from "@tanstack/react-router";
import AdvisorPage from "@/pages/AdvisorPage";

const title = "Advisor — Watch Founders Debate Your Decision | Biased AI";
const description =
  "A belief graph, four founder perspectives that contradict each other, and a synthesis of what transfers to your exact situation.";

export const Route = createFileRoute("/advisor")({
  head: () => ({
    meta: [
      { title },
      { name: "description", content: description },
      { property: "og:title", content: title },
      { property: "og:description", content: description },
    ],
  }),
  component: AdvisorPage,
});