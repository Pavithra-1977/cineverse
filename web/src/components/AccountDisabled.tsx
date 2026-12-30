import { useLogOut } from "./AccountMenu";

export function AccountDisabled() {
  const logOut = useLogOut();
  return (
    <section className="notice">
      <h1>This account is disabled</h1>
      <p>An administrator has turned off access to this account. Contact CineVerse support if you think it's a mistake.</p>
      <button type="button" className="button" onClick={logOut}>
        Log out
      </button>
    </section>
  );
}
