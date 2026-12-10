export default function Table({ columns = [], rows = [], rowKey = 'id', emptyMessage = 'No records found.', className = '' }) {
  if (!rows.length) {
    return (
      <div className="rounded-lg border border-border bg-card p-6 text-center text-sm text-muted-foreground">
        {emptyMessage}
      </div>
    )
  }

  return (
    <div className={`w-full overflow-x-auto rounded-lg border border-border bg-card ${className}`}>
      <table className="w-full border-collapse text-left text-sm">
        <thead className="border-b border-border bg-muted text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          <tr>
            {columns.map((col) => (
              <th key={col.key} scope="col" className={`px-4 py-3 ${col.headerClassName || ''}`}>
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row, idx) => {
            const key = typeof rowKey === 'function' ? rowKey(row, idx) : row[rowKey] ?? idx
            return (
              <tr key={key} className="hover:bg-muted/50 transition-colors duration-150">
                {columns.map((col) => (
                  <td key={col.key} className={`px-4 py-3 align-middle text-foreground ${col.cellClassName || ''}`}>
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
