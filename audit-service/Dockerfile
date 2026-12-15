FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY AuditService/AuditService.csproj AuditService/
RUN dotnet restore AuditService/AuditService.csproj

COPY AuditService/ AuditService/
RUN dotnet publish AuditService/AuditService.csproj -c Release -o /app/publish --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

RUN mkdir -p /data
ENV ASPNETCORE_URLS=http://+:8090
ENV ConnectionStrings__AuditDb="Data Source=/data/audit.db"

COPY --from=build /app/publish .
EXPOSE 8090

ENTRYPOINT ["dotnet", "AuditService.dll"]
