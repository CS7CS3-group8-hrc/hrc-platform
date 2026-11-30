function StatCard({label,value}:{label:string;value: string | number}){
return(
  <div className="rounded-xl border border-border bg-surface p-5 shadow-sm">
    <p className="text-sm text-heading/50">{label}</p>
    <p className="mt-1 text-2xl font-semibold text-heading">{value}</p>
  </div>
)
}
export default StatCard