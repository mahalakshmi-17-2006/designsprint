from django.contrib import admin

# Register your models here.
from .models import MigrantWorkerProfile, JobCategory, Job, JobApplication
admin.site.register(MigrantWorkerProfile)
admin.site.register(JobCategory
)
admin.site.register(Job)
admin.site.register(JobApplication)