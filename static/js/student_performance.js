// =====================================================
// EduSummerizer - Student Performance
// static/js/student_performance.js
// =====================================================

document.addEventListener("DOMContentLoaded", function () {

    loadPerformance();

    async function loadPerformance() {

        const details = document.getElementById("performanceDetails");

        try {

            const response = await fetch("/api/student/performance", { credentials: "include" });

            const data = await response.json();

            if (!data.success) {
                details.innerHTML = "<p>" + (data.message || "Failed to load performance.") + "</p>";
                return;
            }

            const perf = data.performance;

            document.getElementById("progress").innerText = (perf.progress || 0) + "%";
            document.getElementById("score").innerText = (perf.score || 0);
            document.getElementById("tasks").innerText = (perf.tasks || 0);
            document.getElementById("attendance").innerText = (perf.attendance_rate || 0) + "%";

            const overallScore = perf.overall_score !== undefined ? perf.overall_score : 0;
            const quizAverage = perf.quiz_average !== undefined ? perf.quiz_average : 0;
            const quizzesTaken = perf.quizzes_taken !== undefined ? perf.quizzes_taken : 0;
            const latestQuiz = perf.latest_quiz_score !== undefined ? perf.latest_quiz_score : 0;
            const totalTasks = perf.total_tasks !== undefined ? perf.total_tasks : 0;

            details.innerHTML =
                "<div class='metric-row'><span>Overall Score</span><strong>" + overallScore + "%</strong></div>" +
                "<div class='metric-row'><span>Quiz Average</span><strong>" + quizAverage + "%</strong></div>" +
                "<div class='metric-row'><span>Quizzes Taken</span><strong>" + quizzesTaken + "</strong></div>" +
                "<div class='metric-row'><span>Latest Quiz Score</span><strong>" + latestQuiz + "%</strong></div>" +
                "<div class='metric-row'><span>Completed Tasks</span><strong>" + (perf.tasks || 0) + " of " + totalTasks + "</strong></div>" +
                "<div class='metric-row'><span>Attendance</span><strong>" + (perf.attendance_present || 0) + " / " + (perf.attendance_total || 0) + " days</strong></div>" +
                "<div class='progress-bar'><span style='width:" + (perf.progress || 0) + "%'></span></div>";

            const taskPercent = totalTasks ? Math.round((perf.tasks || 0) / totalTasks * 100) : 0;
            const attendancePercent = perf.attendance_rate || 0;
            const overallPercent = Math.min(overallScore, 100);
            const quizPercent = Math.min(quizAverage, 100);

            document.getElementById("chartOverall").innerText = overallPercent + "%";
            document.getElementById("chartQuizAverage").innerText = quizPercent + "%";
            document.getElementById("chartAttendanceRate").innerText = attendancePercent + "%";
            document.getElementById("chartTasks").innerText = taskPercent + "%";

            document.getElementById("barOverall").style.width = overallPercent + "%";
            document.getElementById("barQuizAverage").style.width = quizPercent + "%";
            document.getElementById("barAttendanceRate").style.width = Math.min(attendancePercent, 100) + "%";
            document.getElementById("barTasks").style.width = Math.min(taskPercent, 100) + "%";

            const ring = document.getElementById("overallRing");
            ring.style.background = "conic-gradient(#2563eb " + overallPercent + "%, #e2e8f0 0%)";
            document.getElementById("ringOverallValue").innerText = overallPercent + "%";

            const sparkValues = [
                Math.max(30, Math.min(100, overallPercent * 0.8)),
                Math.max(35, Math.min(100, quizPercent)),
                Math.max(40, Math.min(100, attendancePercent)),
                Math.max(30, Math.min(100, taskPercent)),
                Math.max(50, Math.min(100, overallPercent))
            ];

            document.querySelectorAll(".spark-bar").forEach(function (bar, index) {
                const value = sparkValues[index] || 0;
                bar.style.height = value + "%";
            });

            document.getElementById("goalFill").style.width = Math.min(taskPercent, 100) + "%";
            document.getElementById("goalText").innerText = taskPercent + "%";

        } catch (error) {
            details.innerHTML = "<p>Error: " + error.message + "</p>";
        }

    }

});
