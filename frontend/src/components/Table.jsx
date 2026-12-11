
export default function Table({
  columns = [],
  rows = [],
  rowKey = 'id',
  emptyMessage = 'No records found.',
  className = '',
}) {
  if (!rows.length) {
    return (
      <div
        className={`flex min-h-44 flex-col items-center justify-center rounded-2xl border border-dashed border-border bg-card px-6 py-10 text-center ${className}`}
      >
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-muted/70 text-muted-foreground">
          <svg
            className="h-6 w-6"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.5}
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M3.75 5.25h16.5m-16.5 0A2.25 2.25 0 015.999 3h12.002a2.25 2.25 0 012.249 2.25m-16.5 0v13.5A2.25 2.25 0 006 21h12a2.25 2.25 0 002.25-2.25V5.25M8.25 9h7.5m-7.5 4.5h7.5m-7.5 4.5h3"
            />
          </svg>
        </div>

        <p className="text-sm font-semibold text-foreground">
          {emptyMessage}
        </p>
      </div>
    )
  }

  return (
    <div
      className={`w-full overflow-x-auto rounded-2xl border border-border/80 bg-card shadow-sm shadow-slate-900/[0.03] ${className}`}
    >
      <table className="w-full border-collapse text-left text-sm">
        <thead className="border-b border-border bg-muted/60 text-[11px] font-bold uppercase tracking-[0.1em] text-muted-foreground">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                className={`whitespace-nowrap px-5 py-4 ${col.headerClassName || ''}`}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>

        <tbody className="divide-y divide-border/70">
          {rows.map((row, idx) => {
            const key =
              typeof rowKey === 'function'
                ? rowKey(row, idx)
                : row[rowKey] ?? idx

            return (
              <tr
                key={key}
                className="transition-colors duration-150 hover:bg-muted/40"
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={`px-5 py-4 align-middle leading-6 text-foreground ${col.cellClassName || ''}`}
                  >
                    {col.render ? col.render(row) : row[col.key]}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
