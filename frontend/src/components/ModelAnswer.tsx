import { Fragment } from 'react';

export function ModelAnswer({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*\n]+\*\*)/g);
  return (
    <>
      {parts.map((part, index) => {
        const isBold = part.startsWith('**') && part.endsWith('**');
        return isBold
          ? <strong key={index}>{part.slice(2, -2)}</strong>
          : <Fragment key={index}>{part}</Fragment>;
      })}
    </>
  );
}
