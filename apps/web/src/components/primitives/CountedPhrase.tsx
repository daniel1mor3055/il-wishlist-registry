/**
 * A Hebrew sentence with one number, which has to stay left-to-right.
 * The template marks that number with a null character.
 */
export function CountedPhrase({
  text,
  count,
}: {
  text: (token: string) => string;
  count: number;
}) {
  const [before, after = ""] = text("\u0000").split("\u0000");
  return (
    <>
      {before}
      <span className="ltr-token">{count}</span>
      {after}
    </>
  );
}
