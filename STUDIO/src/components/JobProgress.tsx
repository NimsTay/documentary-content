// Shows the state of one running step: its status, a progress bar (when there is a count of files to make) and its printed log
import type { Job } from "../types";

type JobProgressProps = {
  job?: Job;
  doneCount?: number;
  totalCount?: number;
};

export default function JobProgress({ job, doneCount = 0, totalCount = 0 }: JobProgressProps) {
  // Show a progress bar only when we know how many files the step has to make
  const hasProgressBar = totalCount > 0;
  const progressPercent = hasProgressBar ? Math.round((doneCount / totalCount) * 100) : 0;

  return (
    <div className="job-progress">
      {hasProgressBar && (
        <div className="progress-row">
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: progressPercent + "%" }} />
          </div>
          <span>
            {doneCount} / {totalCount}
          </span>
        </div>
      )}

      {job && (
        <div>
          <span className={"job-status job-status-" + job.status}>{job.status}</span>
          {/* Closed at first, click "log" to see it */}
          <details>
            <summary>log</summary>
            <pre className="job-log">{job.logLines.slice(-40).join("\n")}</pre>
          </details>
        </div>
      )}
    </div>
  );
}
