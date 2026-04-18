from django.urls import path
from . import views

urlpatterns = [
    # ── Public Pages ──────────────────────────────────────────────────────
    path('',        views.home,        name='home'),
    path('signup/', views.signup_page, name='signup_page'),
    path('signin/', views.signin_page, name='signin_page'),

    # ── Authentication AJAX ───────────────────────────────────────────────
    path('api/login/',           views.login_view,           name='api_login'),
    path('api/signup/',          views.signup_view,           name='api_signup'),
    path('api/logout/',          views.logout_view,           name='api_logout'),
    path('api/employer-signup/', views.employer_signup_view,  name='api_employer_signup'),

    # ── Worker Dashboard & Features ───────────────────────────────────────
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('profile/',   views.profile_view,   name='profile'),

    # ── Job Management ────────────────────────────────────────────────────
    path('job/<int:job_id>/', views.job_detail, name='job_detail'),

    # ── Worker AJAX APIs ──────────────────────────────────────────────────
    path('api/search-jobs/',              views.search_jobs,            name='api_search_jobs'),
    path('api/apply-job/<int:job_id>/',   views.apply_job,              name='api_apply_job'),
    path('api/dashboard-stats/',          views.dashboard_stats,        name='api_dashboard_stats'),
    path('api/dashboard-applications/',   views.dashboard_applications, name='api_dashboard_applications'),
    path('api/update-profile/',           views.update_profile,         name='api_update_profile'),
    path('api/change-password/', views.change_password, name='api_change_password'),

    # ── NEW: save worker GPS location ─────────────────────────────────────
    path('api/save-location/', views.save_worker_location, name='api_save_location'),

    # ── Admin / Employer Dashboard ────────────────────────────────────────
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),

    # ── Admin AJAX APIs ───────────────────────────────────────────────────
    path('api/create-job/',                           views.create_job,                name='api_create_job'),
    path('api/update-application/<int:application_id>/', views.update_application_status, name='api_update_application'),
    path('api/admin-stats/',                          views.admin_stats,               name='api_admin_stats'),
    path('api/admin-recent-jobs/',                    views.admin_recent_jobs,         name='api_admin_recent_jobs'),
    path('api/admin-recent-applications/',            views.admin_recent_applications, name='api_admin_recent_applications'),


        # ─── Worker Applications ────────────────────────────────────────────────────
    path('my-applications/', views.my_applications, name='my_applications'),
    path('api/withdraw-application/<int:application_id>/', views.withdraw_application, name='api_withdraw_application'),
    path('api/application-detail/<int:application_id>/', views.application_detail_api, name='api_application_detail'),


path('api/update-job-status/<int:job_id>/', views.update_job_status, name='api_update_job_status'),
path('api/worker-details/<int:worker_id>/', views.worker_details_api, name='api_worker_details'),
path('api/my-jobs/', views.my_jobs_api, name='api_my_jobs'),

]