import type { AuthError } from "@supabase/supabase-js";

const MESSAGES: Record<string, string> = {
  invalid_credentials: "That email and password don't match. Try again or reset your password.",
  email_not_confirmed: "Confirm your email first. Open the link we sent you, then log in.",
  user_already_exists: "This email already has an account. Log in instead.",
  email_exists: "This email already has an account. Log in instead.",
  weak_password: "Choose a stronger password.",
  same_password: "Choose a password that's different from your current one.",
  over_email_send_rate_limit: "Too many emails were sent. Wait a while, then try again.",
  over_request_rate_limit: "Too many attempts. Wait a few minutes, then try again.",
  email_address_not_authorized: "Email sending isn't set up for this address yet. Ask the CineVerse team for help.",
  signup_disabled: "Sign-up is closed right now.",
};

export function authMessage(error: AuthError): string {
  if (error.name === "AuthRetryableFetchError") return "We couldn't reach the login service. Try again soon.";
  return MESSAGES[error.code ?? ""] ?? "Something went wrong with the login service. Please try again.";
}
