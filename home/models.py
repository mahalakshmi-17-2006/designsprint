from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from decimal import Decimal


# ── Job Categories ────────────────────────────────────────────────────────
class JobCategory(models.Model):
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=50, default='work')

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Job Categories"


# ── Job Model ─────────────────────────────────────────────────────────────
class Job(models.Model):
    JOB_STATUS_CHOICES = [
        ('active',   'Active'),
        ('inactive', 'Inactive'),
        ('closed',   'Closed'),
    ]

    title        = models.CharField(max_length=255)
    company      = models.CharField(max_length=255)
    location     = models.CharField(max_length=200)
    description  = models.TextField()
    salary_min   = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    salary_max   = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    category     = models.ForeignKey(JobCategory, on_delete=models.SET_NULL, null=True)
    requirements = models.TextField(blank=True)
    image        = models.ImageField(upload_to='jobs/', blank=True, null=True)
    posted_by    = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posted_jobs')
    status       = models.CharField(max_length=20, choices=JOB_STATUS_CHOICES, default='active')
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)
    country_flag = models.CharField(max_length=100, blank=True)

    # Geographic coordinates of the job site
    latitude  = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def get_salary_range(self):
        if self.salary_min and self.salary_max:
            return f"₹{self.salary_min:,.0f} - ₹{self.salary_max:,.0f}/month"
        elif self.salary_min:
            return f"₹{self.salary_min:,.0f}+/month"
        return "Negotiable"

    def salary_value(self):
        """Numeric salary for sorting – prefer max, fallback to min."""
        if self.salary_max:
            return float(self.salary_max)
        if self.salary_min:
            return float(self.salary_min)
        return 0.0

    def __str__(self):
        return f"{self.title} - {self.company}"

    class Meta:
        ordering = ['-created_at']


# ── Job Application Model ─────────────────────────────────────────────────
class JobApplication(models.Model):
    APPLICATION_STATUS_CHOICES = [
        ('pending',   'Pending'),
        ('approved',  'Approved'),
        ('rejected',  'Rejected'),
        ('interview', 'Interview Scheduled'),
    ]

    worker             = models.ForeignKey(User, on_delete=models.CASCADE, related_name='applications')
    job                = models.ForeignKey(Job,  on_delete=models.CASCADE, related_name='applications')
    applied_at         = models.DateTimeField(auto_now_add=True)
    status             = models.CharField(max_length=20, choices=APPLICATION_STATUS_CHOICES, default='pending')
    cover_letter       = models.TextField(blank=True)
    viewed_by_employer = models.BooleanField(default=False)

    class Meta:
        unique_together = ['worker', 'job']
        ordering        = ['-applied_at']

    def __str__(self):
        name = self.worker.profile.name if hasattr(self.worker, 'profile') else self.worker.username
        return f"{name} → {self.job.title} ({self.status})"


# ── Migrant Worker Profile ────────────────────────────────────────────────
class MigrantWorkerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    name = models.CharField(max_length=255, verbose_name="Full Name")
    age  = models.PositiveIntegerField(validators=[MinValueValidator(18), MaxValueValidator(100)])

    phone_regex = RegexValidator(
        regex=r'^\+?1?\d{9,15}$',
        message="Phone number must be entered in format: '+999999999'. Up to 15 digits.",
    )
    phone_number     = models.CharField(validators=[phone_regex], max_length=17, unique=True, blank=True, null=True)
    address          = models.TextField(max_length=500, blank=True)
    skills           = models.TextField(blank=True, help_text="Comma-separated skills")
    experience_years = models.PositiveIntegerField(default=0, blank=True, null=True)

    # Worker's last-known GPS location (set by browser Geolocation API)
    latitude  = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.name}'s Profile"

    class Meta:
        verbose_name        = "Migrant Worker Profile"
        verbose_name_plural = "Migrant Worker Profiles"


# ── Employer / Business Profile ───────────────────────────────────────────
class EmployerProfile(models.Model):
    user         = models.OneToOneField(User, on_delete=models.CASCADE, related_name="employer_profile")
    company_name = models.CharField(max_length=255, verbose_name="Company / Business Name")
    contact_name = models.CharField(max_length=255, verbose_name="Contact Person Name")

    phone_regex = RegexValidator(
        regex=r'^\+?1?\d{9,15}$',
        message="Phone number must be entered in format: '+999999999'. Up to 15 digits.",
    )
    phone_number        = models.CharField(validators=[phone_regex], max_length=17, unique=True, blank=True, null=True)
    address             = models.TextField(max_length=500, blank=True)
    industry            = models.CharField(max_length=100, blank=True)
    registration_number = models.CharField(max_length=100, blank=True)
    created_at          = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.company_name} ({self.contact_name})"

    class Meta:
        verbose_name        = "Employer Profile"
        verbose_name_plural = "Employer Profiles"