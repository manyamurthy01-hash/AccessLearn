import React from 'react';

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-indigo-700"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

interface MarkdownBlockProps {
  content: string;
  className?: string;
  style?: React.CSSProperties;
}

export function MarkdownBlock({ content, className = '', style }: MarkdownBlockProps) {
  const lines = content.split(/\r?\n/);
  const elements: React.ReactNode[] = [];
  let listItems: { ordered: boolean; text: string }[] = [];

  const flushList = (keyPrefix: number) => {
    if (listItems.length === 0) return;
    const isOrdered = listItems[0].ordered;
    const Tag = isOrdered ? 'ol' : 'ul';
    elements.push(
      <Tag
        key={`list-${keyPrefix}`}
        className={`my-2 space-y-1.5 pl-5 ${isOrdered ? 'list-decimal' : 'list-disc'} text-slate-700`}
      >
        {listItems.map((item, i) => (
          <li key={i} className="leading-relaxed">
            {renderInline(item.text)}
          </li>
        ))}
      </Tag>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(idx);
      return;
    }

    if (line.startsWith('### ')) {
      flushList(idx);
      elements.push(
        <h4 key={idx} className="mt-4 mb-1.5 text-base font-semibold text-slate-900">
          {renderInline(line.slice(4))}
        </h4>
      );
    } else if (line.startsWith('## ')) {
      flushList(idx);
      elements.push(
        <h3 key={idx} className="mt-5 mb-2 text-lg font-semibold text-slate-900">
          {renderInline(line.slice(3))}
        </h3>
      );
    } else if (line.startsWith('# ')) {
      flushList(idx);
      elements.push(
        <h2 key={idx} className="mt-5 mb-2 text-xl font-bold text-slate-900">
          {renderInline(line.slice(2))}
        </h2>
      );
    } else if (/^[-*]\s+/.test(line)) {
      listItems.push({ ordered: false, text: line.replace(/^[-*]\s+/, '') });
    } else if (/^\d+\.\s+/.test(line)) {
      listItems.push({ ordered: true, text: line.replace(/^\d+\.\s+/, '') });
    } else if (line === '---') {
      flushList(idx);
      elements.push(<hr key={idx} className="my-4 border-slate-200" />);
    } else {
      flushList(idx);
      elements.push(
        <p key={idx} className="my-2 leading-relaxed text-slate-700">
          {renderInline(line)}
        </p>
      );
    }
  });

  flushList(lines.length);

  return (
    <div className={`space-y-1 ${className}`} style={style}>
      {elements}
    </div>
  );
}
