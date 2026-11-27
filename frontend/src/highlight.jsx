const TOKEN =
  /("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(#.*$)|\b(import|from|def|return|if|elif|else|and|or|not|in|is|None|True|False|try|except|finally|with|as|for|while|class|pass|raise|lambda)\b/g;

/** Turns one line of Python into text and coloured <span>s. */
export function highlight(line) {
  const parts = [];
  let last = 0;
  let match;
  TOKEN.lastIndex = 0;
  while ((match = TOKEN.exec(line)) !== null) {
    if (match.index > last) parts.push(line.slice(last, match.index));
    const kind = match[1] ? "tok-str" : match[2] ? "tok-com" : "tok-key";
    parts.push(
      <span key={match.index} className={kind}>
        {match[0]}
      </span>,
    );
    last = match.index + match[0].length;
  }
  if (last < line.length) parts.push(line.slice(last));
  return parts;
}