import React from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

interface MarkdownRendererProps {
  content: string
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content }) => {
  return (
    <div className="text-sm leading-relaxed text-foreground break-words space-y-2 transition-all duration-300 ease-out animate-in fade-in-50">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h1 className="text-base sm:text-lg font-bold text-foreground mt-3 mb-1 border-b border-border/50 pb-1 animate-in fade-in duration-300">
              {children}
            </h1>
          ),
          h2: ({ children }) => (
            <h2 className="text-sm sm:text-base font-bold text-primary mt-2.5 mb-1 animate-in fade-in duration-300">
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3 className="text-xs sm:text-sm font-semibold text-foreground mt-2 mb-0.5 animate-in fade-in duration-300">
              {children}
            </h3>
          ),
          p: ({ children }) => (
            <p className="text-xs sm:text-sm leading-relaxed mb-2 last:mb-0 text-foreground/90 font-normal transition-opacity duration-300">
              {children}
            </p>
          ),
          strong: ({ children }) => (
            <strong className="font-semibold text-foreground">{children}</strong>
          ),
          em: ({ children }) => <em className="italic text-foreground/80">{children}</em>,
          ul: ({ children }) => (
            <ul className="list-disc pl-4 space-y-1 my-1.5 text-xs sm:text-sm text-foreground/90">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="list-decimal pl-4 space-y-1 my-1.5 text-xs sm:text-sm text-foreground/90">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="leading-relaxed pl-0.5">{children}</li>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-3 border-primary/60 bg-primary/5 pl-3 py-1.5 my-2 rounded-r-lg text-xs italic text-foreground/90">
              {children}
            </blockquote>
          ),
          code: ({ className, children, ...props }) => {
            const isInline = !className
            if (isInline) {
              return (
                <code
                  className="rounded bg-muted px-1.5 py-0.5 font-mono text-[11px] font-medium text-primary border border-border/60"
                  {...props}
                >
                  {children}
                </code>
              )
            }
            return (
              <pre className="overflow-x-auto rounded-lg bg-muted/70 p-2.5 font-mono text-xs border border-border my-2">
                <code className={className} {...props}>
                  {children}
                </code>
              </pre>
            )
          },
          table: ({ children }) => (
            <div className="overflow-x-auto my-2 rounded-lg border border-border">
              <table className="min-w-full text-xs text-left divide-y divide-border">
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-muted text-muted-foreground font-semibold">{children}</thead>
          ),
          th: ({ children }) => <th className="px-2.5 py-1.5 text-[11px] font-medium">{children}</th>,
          td: ({ children }) => <td className="px-2.5 py-1.5 text-[11px] border-t border-border/50">{children}</td>,
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="text-primary underline font-medium hover:opacity-80 transition-opacity"
            >
              {children}
            </a>
          ),
          hr: () => <hr className="my-3 border-border/60" />,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
}
