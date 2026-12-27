FROM registry.access.redhat.com/ubi9/httpd-24:latest

COPY index.html /var/www/html/index.html
COPY dashboard-proxy.conf /etc/httpd/conf.d/dashboard-proxy.conf

# Allow OpenShift arbitrary UIDs to access HTTPD log files.
RUN chmod -R g=u /var/log/httpd

EXPOSE 8080
