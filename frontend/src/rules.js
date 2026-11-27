// Friendly names for the 7 BugSense rules, and which group each belongs to.
export const RULES = {
  "hardcoded-secret": { title: "Hardcoded secret", category: "Security" },
  "dangerous-call": { title: "Dangerous call (eval / exec)", category: "Security" },
  "bare-except": { title: "Bare except", category: "Reliability" },
  "unclosed-file": { title: "File is never closed", category: "Reliability" },
  "mutable-default-argument": { title: "Mutable default argument", category: "Reliability" },
  "identity-compare-literal": { title: "Identity check on a literal", category: "Reliability" },
  "unused-variable": { title: "Unused variable", category: "Reliability" },
};

export function ruleTitle(rule) {
  return RULES[rule]?.title ?? rule;
}