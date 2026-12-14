/** What was asked for is not there: it has gone, or never was. */
export class NotFoundError extends Error {
  name = "NotFoundError";
}

/** The public demo will not take the question for now (429). The message is written for the
 * person asking. */
export class TooManyRequestsError extends Error {
  name = "TooManyRequestsError";

  constructor(
    message: string,
    /** Seconds to wait before asking again, when the service says. */
    readonly retryAfter: number | null,
  ) {
    super(message);
  }
}
