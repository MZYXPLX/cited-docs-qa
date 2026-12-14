"use client";

import { X } from "lucide-react";
import { Dialog } from "radix-ui";
import { Fragment, useEffect, useRef, useState, useSyncExternalStore } from "react";

const WIDE = "(min-width: 64rem)";

function subscribeToWidth(notify: () => void) {
  const query = window.matchMedia(WIDE);
  query.addEventListener("change", notify);
  return () => query.removeEventListener("change", notify);
}

interface Props<T> {
  /** What the panel is showing, or null when it is closed. */
  value: T | null;
  /** Changes when the panel moves on to something else. */
  keyOf: (value: T) => string;
  onClose: () => void;
  /** Gives focus back to the control that opened the panel. */
  onReturnFocus: () => void;
  children: (value: T) => React.ReactNode;
}

/**
 * On wide screens a column beside the page, so both can be read together.
 * On narrow screens a modal sheet from the bottom.
 */
export function SidePanel<T>({ value, keyOf, onClose, onReturnFocus, children }: Props<T>) {
  const wide = useSyncExternalStore(
    subscribeToWidth,
    () => window.matchMedia(WIDE).matches,
    () => false,
  );
  // Keep the last value so the panel still has content while it animates out.
  const [shown, setShown] = useState<T | null>(value);
  if (value && value !== shown) setShown(value);

  const content = useRef<HTMLDivElement>(null);
  const key = value ? keyOf(value) : undefined;
  const previousKey = useRef(key);

  useEffect(() => {
    // Switching while open: move focus back into the panel.
    if (key && previousKey.current && key !== previousKey.current) content.current?.focus();
    previousKey.current = key;
  }, [key]);

  return (
    <Dialog.Root open={value !== null} onOpenChange={(open) => !open && onClose()} modal={!wide}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-scrim data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in" />
        <Dialog.Content
          ref={content}
          tabIndex={-1}
          // Beside the page, clicking it must not close the panel.
          onInteractOutside={(event) => wide && event.preventDefault()}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            onReturnFocus();
          }}
          className="fixed inset-x-0 bottom-0 z-40 flex max-h-[85dvh] flex-col rounded-t-lg border-t border-line bg-surface shadow-2xl data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in lg:top-(--header-height) lg:left-auto lg:max-h-none lg:w-panel lg:rounded-none lg:border-t-0 lg:border-l lg:shadow-none lg:data-[state=closed]:animate-side-out lg:data-[state=open]:animate-side-in"
        >
          {shown && <Fragment key={keyOf(shown)}>{children(shown)}</Fragment>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

interface HeaderProps {
  title: string;
  closeLabel: string;
  /** Must include a Dialog.Description. */
  children: React.ReactNode;
}

export function PanelHeader({ title, closeLabel, children }: HeaderProps) {
  return (
    <div className="flex items-start gap-3 border-b border-line px-5 py-4">
      <div className="min-w-0 flex-1">
        <Dialog.Title className="text-body font-semibold">{title}</Dialog.Title>
        {children}
      </div>
      <Dialog.Close
        aria-label={closeLabel}
        className="-mr-2 grid size-9 shrink-0 place-items-center rounded-md text-ink-muted hover:bg-accent-wash hover:text-ink"
      >
        <X aria-hidden className="size-5" strokeWidth={1.75} />
      </Dialog.Close>
    </div>
  );
}
