import React from 'react';

function renderInline(line: string): React.ReactNode[] {
  const parts = line.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((p, idx) => {
    if (p.startsWith('`') && p.endsWith('`') && p.length > 2) {
      return (
        <code key={idx} className="inline-code">
          {p.slice(1, -1)}
        </code>
      );
    }
    if (p.startsWith('**') && p.endsWith('**') && p.length > 4) {
      return <strong key={idx}>{p.slice(2, -2)}</strong>;
    }
    return <React.Fragment key={idx}>{p}</React.Fragment>;
  });
}

export const RichMarkdown: React.FC<{ content: string }> = ({ content }) => {
  const blocks = content.split(/(```[\s\S]*?```)/g);
  return (
    <div className="md-body">
      {blocks.map((blk, bIdx) => {
        if (blk.startsWith('```') && blk.endsWith('```')) {
          const inner = blk.replace(/^```[^\n]*\n?/, '').replace(/```$/, '');
          return (
            <pre key={bIdx}>
              <code>{inner}</code>
            </pre>
          );
        }
        const lines = blk.split('\n');
        return (
          <div key={bIdx}>
            {lines.map((ln, lIdx) => {
              const trimmed = ln.trim();
              if (!trimmed) return <div key={lIdx} style={{ height: '0.4rem' }} />;
              if (trimmed.startsWith('### ')) return <h3 key={lIdx}>{renderInline(trimmed.slice(4))}</h3>;
              if (trimmed.startsWith('## ')) return <h2 key={lIdx}>{renderInline(trimmed.slice(3))}</h2>;
              if (trimmed.startsWith('# ')) return <h1 key={lIdx}>{renderInline(trimmed.slice(2))}</h1>;
              if (trimmed.startsWith('> ')) return <blockquote key={lIdx}>{renderInline(trimmed.slice(2))}</blockquote>;
              if (trimmed.startsWith('- ') || trimmed.startsWith('• ')) {
                return (
                  <div key={lIdx} style={{ paddingRight: '0.6rem', marginBottom: '0.2rem' }}>
                    • {renderInline(trimmed.slice(2))}
                  </div>
                );
              }
              return <div key={lIdx}>{renderInline(ln)}</div>;
            })}
          </div>
        );
      })}
    </div>
  );
};
