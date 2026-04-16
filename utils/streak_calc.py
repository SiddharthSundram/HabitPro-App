from datetime import datetime, date

def calculate_streak(logs):
    if not logs: return 0
    
    log_dates = [datetime.strptime(d, "%Y-%m-%d").date() for d in logs]
    streak = 0
    current_check = date.today()
    
    # If the latest log is older than yesterday, streak is broken
    if log_dates[0] < current_check and (current_check - log_dates[0]).days > 1:
        return 0
        
    for log_date in log_dates:
        if log_date == current_check or (current_check - log_date).days == 1:
            streak += 1
            current_check = log_date
        else:
            break
    return streak