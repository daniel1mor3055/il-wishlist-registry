import { expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

/** WCAG 2.0/2.1 A and AA. Only serious and critical impacts fail. */
const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];

export async function expectNoSerious(page) {
  const { violations } = await new AxeBuilder({ page })
    // Next dev overlay is injected by `next dev` and is not product UI.
    .exclude("nextjs-portal")
    .withTags(WCAG_TAGS)
    .analyze();
  const serious = violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  expect(serious, format(serious)).toEqual([]);
}

function format(violations) {
  return violations
    .map((violation) => {
      const nodes = violation.nodes
        .map((node) => {
          const target = node.target
            .map((part) => (Array.isArray(part) ? part.join(" ") : part))
            .join(" ");
          return `target: ${target}\n${(node.failureSummary ?? "").trim()}`;
        })
        .join("\n");
      return `${violation.id} (${violation.impact}): ${violation.help}\n${nodes}`;
    })
    .join("\n\n");
}
