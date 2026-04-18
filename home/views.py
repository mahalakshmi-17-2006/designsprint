from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from django.db import IntegrityError, transaction
import json
import math

from .models import (
    MigrantWorkerProfile, EmployerProfile, Job, JobApplication, JobCategory
)


# ─── Helpers ──────────────────────────────────────────────────────────────

def haversine_km(lat1, lon1, lat2, lon2):
    """Return great-circle distance in kilometres between two GPS points."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi       = math.radians(lat2 - lat1)
    dlambda    = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def job_to_dict(job, worker_lat=None, worker_lon=None):
    """Serialise a Job object to a plain dict for JSON responses."""
    distance_km = None
    if worker_lat and worker_lon and job.latitude and job.longitude:
        distance_km = round(haversine_km(worker_lat, worker_lon, job.latitude, job.longitude), 1)

    return {
        'id':           job.id,
        'title':        job.title,
        'company':      job.company,
        'location':     job.location,
        'salary':       job.get_salary_range(),
        'salary_value': job.salary_value(),
        'category':     job.category.name if job.category else '',
        'created_at':   job.created_at.strftime('%b %d'),
        'country_flag': job.country_flag,
        'distance_km':  distance_km,
        'has_coords':   bool(job.latitude and job.longitude),
        'image_url':    job.image.url if job.image else None,
    }


# ─── Public Pages ─────────────────────────────────────────────────────────

def home(request):
    jobs = Job.objects.filter(status='active')[:6]
    return render(request, 'home.html', {'recent_jobs': jobs})

def signup_page(request):
    return render(request, 'signup.html')

def signin_page(request):
    return render(request, 'signin.html')


# ─── Authentication (AJAX) ─────────────────────────────────────────────────

@require_http_methods(["POST"])
def login_view(request):
    try:
        data = json.loads(request.body) if request.content_type == 'application/json' else request.POST
        username_or_email = (data.get('username') or data.get('email', '')).strip()
        password          = data.get('password', '').strip()

        if not username_or_email or not password:
            return JsonResponse({'success': False, 'error': 'Username/Email and password required'})

        user = authenticate(request, username=username_or_email, password=password)
        if user is None:
            try:
                obj  = User.objects.get(email__iexact=username_or_email)
                user = authenticate(request, username=obj.username, password=password)
            except User.DoesNotExist:
                pass

        if user and user.is_active:
            login(request, user)
            is_worker   = hasattr(user, 'profile')
            is_employer = hasattr(user, 'employer_profile')
            redirect_url = '/admin-dashboard/' if (user.is_staff or user.is_superuser) else '/dashboard/'
            user_type    = 'Worker' if is_worker else ('Employer' if is_employer else 'Admin')
            return JsonResponse({
                'success': True, 'message': 'Login successful!',
                'user_id': user.id, 'username': user.username,
                'user_type': user_type, 'is_worker': is_worker,
                'is_employer': is_employer, 'redirect_url': redirect_url,
            })
        return JsonResponse({'success': False, 'error': 'Invalid credentials'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Login failed'})


@require_http_methods(["POST"])
@transaction.atomic
def signup_view(request):
    data = request.POST
    if User.objects.filter(username=data.get('username')).exists():
        return JsonResponse({'success': False, 'error': 'Username already exists'})
    if User.objects.filter(email=data.get('email')).exists():
        return JsonResponse({'success': False, 'error': 'Email already registered'})
    try:
        user = User.objects.create_user(
            username=data.get('username'), email=data.get('email'), password=data.get('password'))
        MigrantWorkerProfile.objects.create(
            user=user, name=data.get('name'), age=int(data.get('age')),
            phone_number=data.get('phone_number', '') or None,
            address=data.get('address', ''))
        login(request, user)
        return JsonResponse({'success': True, 'message': 'Welcome to MigrantJobs Hub!', 'redirect_url': '/dashboard/'})
    except (IntegrityError, ValueError):
        return JsonResponse({'success': False, 'error': 'Invalid data provided'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Signup failed'})


@require_http_methods(["POST"])
@transaction.atomic
def employer_signup_view(request):
    data = request.POST
    for field in ['username', 'email', 'password', 'company_name', 'contact_name']:
        if not data.get(field, '').strip():
            return JsonResponse({'success': False, 'error': f'{field.replace("_"," ").title()} is required.'})

    if User.objects.filter(username=data.get('username')).exists():
        return JsonResponse({'success': False, 'error': 'Username already exists'})
    if User.objects.filter(email=data.get('email')).exists():
        return JsonResponse({'success': False, 'error': 'Email already registered'})
    try:
        user = User.objects.create_user(
            username=data.get('username').strip(), email=data.get('email').strip(),
            password=data.get('password'), first_name=data.get('contact_name', '').strip())
        user.is_staff = True
        user.save()
        EmployerProfile.objects.create(
            user=user,
            company_name=data.get('company_name', '').strip(),
            contact_name=data.get('contact_name', '').strip(),
            phone_number=data.get('phone_number', '').strip() or None,
            address=data.get('address', '').strip(),
            industry=data.get('industry', '').strip(),
            registration_number=data.get('registration_number', '').strip())
        login(request, user)
        return JsonResponse({'success': True,
                             'message': f'Welcome, {user.first_name}! Your employer account is ready.',
                             'redirect_url': '/admin-dashboard/'})
    except (IntegrityError, ValueError):
        return JsonResponse({'success': False, 'error': 'Invalid data provided'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Signup failed. Please try again.'})


@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    return JsonResponse({'success': True, 'message': 'Logged out successfully', 'redirect_url': '/'})


# ─── Worker Location ───────────────────────────────────────────────────────

@require_http_methods(["POST"])
@login_required
def save_worker_location(request):
    """Save worker's GPS coordinates from browser Geolocation API."""
    if not hasattr(request.user, 'profile'):
        return JsonResponse({'success': False, 'error': 'Not a worker account'})
    try:
        data = json.loads(request.body)
        lat  = float(data.get('latitude'))
        lon  = float(data.get('longitude'))
        profile           = request.user.profile
        profile.latitude  = lat
        profile.longitude = lon
        profile.save(update_fields=['latitude', 'longitude'])
        return JsonResponse({'success': True, 'latitude': lat, 'longitude': lon})
    except (TypeError, ValueError, KeyError):
        return JsonResponse({'success': False, 'error': 'Invalid coordinates'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Could not save location'})


# ─── Worker Dashboard ──────────────────────────────────────────────────────

@login_required
def dashboard_view(request):
    if not hasattr(request.user, 'profile'):
        return redirect('/signup/')

    profile = request.user.profile
    stats = {
        'total_jobs':   Job.objects.filter(status='active').count(),
        'applied_jobs': JobApplication.objects.filter(worker=request.user).count(),
        'approved_jobs':JobApplication.objects.filter(worker=request.user, status='approved').count(),
        'pending_jobs': JobApplication.objects.filter(worker=request.user, status='pending').count(),
        'interviews':   JobApplication.objects.filter(worker=request.user, status='interview').count(),
    }
    applied_jobs     = JobApplication.objects.filter(worker=request.user).select_related('job__category').order_by('-applied_at')[:5]
    recommended_jobs = Job.objects.filter(status='active').select_related('category').order_by('-created_at')[:8]

    # Build geo-sorted recommended jobs if worker has a saved location
    wlat, wlon = profile.latitude, profile.longitude
    if wlat and wlon:
        jobs_qs = list(Job.objects.filter(status='active').select_related('category'))
        # Annotate distance and sort: nearby first, then fallback to salary desc
        def sort_key(j):
            if j.latitude and j.longitude:
                return (0, haversine_km(wlat, wlon, j.latitude, j.longitude), -j.salary_value())
            return (1, 0, -j.salary_value())
        recommended_jobs = sorted(jobs_qs, key=sort_key)[:8]

    categories = JobCategory.objects.all()

    return render(request, 'dashboard.html', {
        'profile':          profile,
        'stats':            stats,
        'applied_jobs':     applied_jobs,
        'recommended_jobs': recommended_jobs,
        'categories':       categories,
        'worker_lat':       wlat or '',
        'worker_lon':       wlon or '',
    })


# ─── Job Search (AJAX) ────────────────────────────────────────────────────

@require_http_methods(["GET"])
@login_required
def search_jobs(request):
    """
    Query params:
      q          – keyword (title / company / location)
      category   – JobCategory id
      location   – text filter on location field
      sort_by    – 'nearby' | 'salary' | 'recent'  (default: nearby if coords exist)
      radius_km  – filter to jobs within N km (requires worker coords saved)
    """
    query      = request.GET.get('q', '').strip()
    category_id= request.GET.get('category', '').strip()
    location   = request.GET.get('location', '').strip()
    sort_by    = request.GET.get('sort_by', 'nearby')
    radius_km  = request.GET.get('radius_km', '')

    jobs = Job.objects.filter(status='active').select_related('category')

    if query:
        jobs = jobs.filter(
            Q(title__icontains=query) | Q(company__icontains=query) | Q(location__icontains=query)
        )
    if category_id:
        jobs = jobs.filter(category_id=category_id)
    if location:
        jobs = jobs.filter(location__icontains=location)

    # Worker coordinates (from saved profile OR passed in query string for first-load)
    wlat = wlon = None
    if hasattr(request.user, 'profile'):
        wlat = request.user.profile.latitude
        wlon = request.user.profile.longitude

    # Override with freshly-sent coords if provided
    try:
        wlat = float(request.GET.get('lat', wlat))
        wlon = float(request.GET.get('lon', wlon))
    except (TypeError, ValueError):
        pass

    jobs_list = list(jobs)

    # Geo distance filter
    if radius_km and wlat and wlon:
        try:
            r = float(radius_km)
            jobs_list = [j for j in jobs_list
                         if j.latitude and j.longitude and
                         haversine_km(wlat, wlon, j.latitude, j.longitude) <= r]
        except ValueError:
            pass

    # Sorting
    if sort_by == 'salary':
        jobs_list.sort(key=lambda j: -j.salary_value())
    elif sort_by == 'recent':
        jobs_list.sort(key=lambda j: j.created_at, reverse=True)
    else:  # nearby (default)
        def nearby_key(j):
            if wlat and wlon and j.latitude and j.longitude:
                return (0, haversine_km(wlat, wlon, j.latitude, j.longitude))
            return (1, 0)
        jobs_list.sort(key=nearby_key)

    return JsonResponse({
        'jobs':       [job_to_dict(j, wlat, wlon) for j in jobs_list[:20]],
        'total':      len(jobs_list),
        'worker_lat': wlat,
        'worker_lon': wlon,
    })


# ─── Job Detail & Apply ────────────────────────────────────────────────────

@login_required
def job_detail(request, job_id):
    job     = get_object_or_404(Job, id=job_id, status='active')
    applied = JobApplication.objects.filter(worker=request.user, job=job).exists()
    return render(request, 'job_detail.html', {'job': job, 'applied': applied})


@require_http_methods(["POST"])
@login_required
def apply_job(request, job_id):
    job = get_object_or_404(Job, id=job_id, status='active')
    if JobApplication.objects.filter(worker=request.user, job=job).exists():
        return JsonResponse({'success': False, 'error': 'Already applied to this job'})
    try:
        JobApplication.objects.create(
            worker=request.user, job=job,
            cover_letter=request.POST.get('cover_letter', ''))
        return JsonResponse({'success': True, 'message': 'Application submitted successfully!'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Application failed'})


# ─── Admin / Employer ─────────────────────────────────────────────────────

def is_admin_or_employer(user):
    return user.is_staff or user.is_superuser


@login_required
@user_passes_test(is_admin_or_employer)
def admin_dashboard(request):
    stats = {
        'total_jobs':   Job.objects.count(),
        'active_jobs':  Job.objects.filter(status='active').count(),
        'applications': JobApplication.objects.count(),
        'workers':      MigrantWorkerProfile.objects.count(),
    }
    recent_jobs         = Job.objects.filter(posted_by=request.user).select_related('category').order_by('-created_at')[:5]
    recent_applications = JobApplication.objects.filter(
        job__posted_by=request.user).select_related('worker__profile', 'job').order_by('-applied_at')[:10]
    return render(request, 'admin_dashboard.html', {
        'stats': stats, 'recent_jobs': recent_jobs,
        'recent_applications': recent_applications,
        'categories': JobCategory.objects.all(),
    })


@require_http_methods(["POST"])
@login_required
@user_passes_test(is_admin_or_employer)
@transaction.atomic
def create_job(request):
    try:
        salary_min = float(request.POST['salary_min']) if request.POST.get('salary_min') else None
        salary_max = float(request.POST['salary_max']) if request.POST.get('salary_max') else None
        latitude   = float(request.POST['latitude'])   if request.POST.get('latitude')   else None
        longitude  = float(request.POST['longitude'])  if request.POST.get('longitude')  else None
        job = Job.objects.create(
            title=request.POST['title'], company=request.POST['company'],
            location=request.POST['location'], description=request.POST['description'],
            salary_min=salary_min, salary_max=salary_max,
            category_id=request.POST.get('category'),
            requirements=request.POST.get('requirements', ''),
            posted_by=request.user,
            country_flag=request.POST.get('country_flag', ''),
            latitude=latitude, longitude=longitude)
        return JsonResponse({'success': True, 'job_id': job.id, 'message': 'Job posted successfully!'})
    except (ValueError, IntegrityError):
        return JsonResponse({'success': False, 'error': 'Invalid data provided'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Failed to post job'})


@require_http_methods(["POST"])
@login_required
@user_passes_test(is_admin_or_employer)
def update_application_status(request, application_id):
    try:
        application = get_object_or_404(JobApplication, id=application_id, job__posted_by=request.user)
        status = request.POST.get('status')
        if status in ['pending', 'approved', 'rejected', 'interview']:
            application.status = status
            application.save()
            return JsonResponse({'success': True, 'message': f'Status updated to {status}'})
        return JsonResponse({'success': False, 'error': 'Invalid status'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Update failed'})


# ─── Worker AJAX APIs ──────────────────────────────────────────────────────

@login_required
def dashboard_stats(request):
    if not hasattr(request.user, 'profile'):
        return JsonResponse({'error': 'Access denied'})
    return JsonResponse({
        'total_jobs':    Job.objects.filter(status='active').count(),
        'applied_jobs':  JobApplication.objects.filter(worker=request.user).count(),
        'approved_jobs': JobApplication.objects.filter(worker=request.user, status='approved').count(),
        'interviews':    JobApplication.objects.filter(worker=request.user, status='interview').count(),
    })


@login_required
def dashboard_applications(request):
    if not hasattr(request.user, 'profile'):
        return JsonResponse({'error': 'Access denied'})
    apps = JobApplication.objects.filter(worker=request.user).select_related('job').order_by('-applied_at')[:5]
    return JsonResponse({'applications': [{
        'job_title': a.job.title, 'company': a.job.company,
        'status': a.status, 'date': a.applied_at.strftime('%b %d'), 'job_id': a.job.id
    } for a in apps]})


# ─── Admin AJAX APIs ───────────────────────────────────────────────────────

@login_required
@user_passes_test(is_admin_or_employer)
def admin_stats(request):
    return JsonResponse({
        'total_jobs':   Job.objects.count(),
        'active_jobs':  Job.objects.filter(status='active').count(),
        'applications': JobApplication.objects.count(),
        'workers':      MigrantWorkerProfile.objects.count(),
    })


@login_required
@user_passes_test(is_admin_or_employer)
def admin_recent_jobs(request):
    jobs = Job.objects.filter(posted_by=request.user).order_by('-created_at')[:5]
    return JsonResponse({'jobs': [{
        'id': j.id, 'title': j.title, 'company': j.company,
        'location': j.location, 'status': j.status,
        'applications_count': j.applications.count()
    } for j in jobs]})


@login_required
@user_passes_test(is_admin_or_employer)
def admin_recent_applications(request):
    apps = JobApplication.objects.filter(
        job__posted_by=request.user).select_related('worker__profile', 'job').order_by('-applied_at')[:10]
    return JsonResponse({'applications': [{
        'id': a.id,
        'worker_name':  a.worker.profile.name if hasattr(a.worker, 'profile') else a.worker.username,
        'worker_email': a.worker.email,
        'job_title':    a.job.title,
        'status':       a.status,
        'applied_at':   a.applied_at.strftime('%b %d'),
    } for a in apps]})


# ─── Profile ───────────────────────────────────────────────────────────────

@login_required
def profile_view(request):
    if not hasattr(request.user, 'profile'):
        return redirect('/signup/')
    return render(request, 'profile.html', {'profile': request.user.profile})


@require_http_methods(["POST"])
@login_required
def update_profile(request):
    if not hasattr(request.user, 'profile'):
        return JsonResponse({'success': False, 'error': 'Profile not found'})
    try:
        p = request.user.profile
        p.name         = request.POST.get('name',         p.name)
        p.phone_number = request.POST.get('phone_number', p.phone_number)
        p.address      = request.POST.get('address',      p.address)
        p.skills       = request.POST.get('skills',       p.skills)
        p.save()
        return JsonResponse({'success': True, 'message': 'Profile updated successfully'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Update failed'})


# Add this import at the top with your other imports
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

# ─── My Applications Page ──────────────────────────────────────────────────────

@login_required
def my_applications(request):
    """
    Display all applications of the logged-in worker with filtering and pagination.
    """
    if not hasattr(request.user, 'profile'):
        return redirect('/signup/')
    
    # Get all applications for this worker
    applications = JobApplication.objects.filter(worker=request.user).select_related('job', 'job__category').order_by('-applied_at')
    
    # Get filter parameter
    status_filter = request.GET.get('status', '')
    
    if status_filter and status_filter in ['pending', 'approved', 'rejected', 'interview']:
        applications = applications.filter(status=status_filter)
    
    # Pagination (10 applications per page)
    paginator = Paginator(applications, 10)
    page = request.GET.get('page', 1)
    
    try:
        applications_page = paginator.page(page)
    except PageNotAnInteger:
        applications_page = paginator.page(1)
    except EmptyPage:
        applications_page = paginator.page(paginator.num_pages)
    
    # Get application statistics
    stats = {
        'total': JobApplication.objects.filter(worker=request.user).count(),
        'pending': JobApplication.objects.filter(worker=request.user, status='pending').count(),
        'approved': JobApplication.objects.filter(worker=request.user, status='approved').count(),
        'rejected': JobApplication.objects.filter(worker=request.user, status='rejected').count(),
        'interview': JobApplication.objects.filter(worker=request.user, status='interview').count(),
    }
    
    return render(request, 'my_applications.html', {
        'applications': applications_page,
        'stats': stats,
        'current_filter': status_filter,
        'profile': request.user.profile,
    })


# ─── Withdraw Application (AJAX) ──────────────────────────────────────────────

@require_http_methods(["POST"])
@login_required
def withdraw_application(request, application_id):
    """
    Allow worker to withdraw a pending application.
    """
    try:
        application = get_object_or_404(JobApplication, id=application_id, worker=request.user)
        
        # Only allow withdrawal if application is still pending
        if application.status == 'pending':
            application.delete()
            return JsonResponse({'success': True, 'message': 'Application withdrawn successfully!'})
        else:
            return JsonResponse({'success': False, 'error': 'Cannot withdraw application - status is already ' + application.status})
    except Exception as e:
        return JsonResponse({'success': False, 'error': 'Failed to withdraw application'})


# ─── Get Application Details (AJAX) ───────────────────────────────────────────

@login_required
def application_detail_api(request, application_id):
    """
    Get detailed information about a specific application for modal display.
    """
    try:
        application = get_object_or_404(JobApplication, id=application_id, worker=request.user)
        
        return JsonResponse({
            'success': True,
            'application': {
                'id': application.id,
                'job_title': application.job.title,
                'company': application.job.company,
                'job_location': application.job.location,
                'status': application.status,
                'applied_at': application.applied_at.strftime('%B %d, %Y at %I:%M %p'),
                'cover_letter': application.cover_letter or 'No cover letter provided.',
                'job_description': application.job.description,
                'job_requirements': application.job.requirements,
                'salary_range': application.job.get_salary_range(),
                'job_id': application.job.id,
            }
        })
    except Exception:
        return JsonResponse({'success': False, 'error': 'Application not found'})
    

@require_http_methods(["POST"])
@login_required
def change_password(request):
    """Allow user to change their password."""
    try:
        current_password = request.POST.get('current_password', '').strip()
        new_password = request.POST.get('new_password', '').strip()
        
        # Validate current password
        if not request.user.check_password(current_password):
            return JsonResponse({'success': False, 'error': 'Current password is incorrect'})
        
        # Validate new password length
        if len(new_password) < 8:
            return JsonResponse({'success': False, 'error': 'New password must be at least 8 characters long'})
        
        # Change password
        request.user.set_password(new_password)
        request.user.save()
        
        # Re-authenticate the user to keep them logged in
        from django.contrib.auth import update_session_auth_hash
        update_session_auth_hash(request, request.user)
        
        return JsonResponse({'success': True, 'message': 'Password changed successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': 'Failed to change password'})
    

# Add these new views for the enhanced admin dashboard

@require_http_methods(["POST"])
@login_required
@user_passes_test(is_admin_or_employer)
def update_job_status(request, job_id):
    """Update the status of a job (active/inactive/closed)."""
    try:
        job = get_object_or_404(Job, id=job_id, posted_by=request.user)
        status = request.POST.get('status')
        
        if status in ['active', 'inactive', 'closed']:
            job.status = status
            job.save()
            return JsonResponse({'success': True, 'message': f'Job status updated to {status}'})
        return JsonResponse({'success': False, 'error': 'Invalid status'})
    except Exception:
        return JsonResponse({'success': False, 'error': 'Failed to update job status'})


@login_required
@user_passes_test(is_admin_or_employer)
def worker_details_api(request, worker_id):
    """Get detailed information about a worker for the admin modal."""
    try:
        worker = get_object_or_404(User, id=worker_id)
        
        # Only return workers who have applied to this employer's jobs
        has_applied = JobApplication.objects.filter(
            worker=worker,
            job__posted_by=request.user
        ).exists()
        
        if not has_applied:
            return JsonResponse({'success': False, 'error': 'Access denied'})
        
        # Get worker profile
        profile = None
        if hasattr(worker, 'profile'):
            profile = worker.profile
        
        # Get applications for this worker to this employer's jobs
        applications = JobApplication.objects.filter(
            worker=worker,
            job__posted_by=request.user
        ).select_related('job')
        
        return JsonResponse({
            'success': True,
            'worker': {
                'id': worker.id,
                'username': worker.username,
                'email': worker.email,
                'name': profile.name if profile else worker.username,
                'age': profile.age if profile else None,
                'phone_number': profile.phone_number if profile else None,
                'address': profile.address if profile else None,
                'skills': profile.skills if profile else '',
                'experience_years': profile.experience_years if profile else 0,
                'latitude': profile.latitude if profile else None,
                'longitude': profile.longitude if profile else None,
                'applications': [{
                    'job_title': app.job.title,
                    'job_id': app.job.id,
                    'status': app.status,
                    'applied_at': app.applied_at.strftime('%B %d, %Y')
                } for app in applications]
            }
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': 'Worker not found'})


@login_required
@user_passes_test(is_admin_or_employer)
def my_jobs_api(request):
    """Get all jobs posted by the current employer."""
    jobs = Job.objects.filter(posted_by=request.user).select_related('category').order_by('-created_at')
    
    return JsonResponse({
        'success': True,
        'jobs': [{
            'id': job.id,
            'title': job.title,
            'company': job.company,
            'location': job.location,
            'salary_range': job.get_salary_range(),
            'status': job.status,
            'applications_count': job.applications.count(),
            'created_at': job.created_at.strftime('%b %d, %Y')
        } for job in jobs]
    })