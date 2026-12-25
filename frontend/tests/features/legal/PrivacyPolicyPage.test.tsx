// @vitest-environment happy-dom
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PrivacyPolicyPage } from "@/features/legal/PrivacyPolicyPage";

describe("PrivacyPolicyPage", () => {
  it("points deletion requests to email contact", () => {
    render(<PrivacyPolicyPage />);

    expect(screen.getByRole("link", { name: /tielemans\.jorim@gmail\.com/i })).toHaveAttribute(
      "href",
      "mailto:tielemans.jorim@gmail.com",
    );
  });
});
