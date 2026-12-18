import { within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { screen } from "@testing-library/react";

// The composer-footer domain control: a button named "Lĩnh vực · <current>".
export const DOMAIN_TRIGGER = /^Lĩnh vực · /;

type User = ReturnType<typeof userEvent.setup> | typeof userEvent;

// Opens the domain menu and chooses one radio row by its label.
export async function pickDomain(
  user: User,
  label: string,
  scope: HTMLElement = document.body,
) {
  await user.click(await within(scope).findByRole("button", { name: DOMAIN_TRIGGER }));
  await user.click(await screen.findByRole("menuitemradio", { name: label }));
}
