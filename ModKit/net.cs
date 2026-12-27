using System;
using System.Net;
using System.IO;
using System.Diagnostics;
using System.Threading.Tasks;

public static class WorkshopNet {
    static HttpWebRequest Open(string url, int timeout) {
        var req = (HttpWebRequest)WebRequest.Create(url);
        req.UserAgent = "DragonSpirits-ModKit/1.4";
        req.Timeout = timeout;
        req.ReadWriteTimeout = timeout;
        req.KeepAlive = false;
        req.MaximumAutomaticRedirections = 4;
        return req;
    }

    public static Task<double> Sample(string url) {
        return Task.Run(() => {
            try {
                const int target = 512 * 1024;
                var req = Open(url, 7500);
                req.AddRange(0, target - 1);
                var sw = Stopwatch.StartNew();
                using (var res = (HttpWebResponse)req.GetResponse())
                using (var src = res.GetResponseStream()) {
                    if (res.ResponseUri.Scheme != "https") return 0.0;
                    var buf = new byte[target];
                    int total=0;
                    while (total < target) {
                        int n=src.Read(buf, total, target-total);
                        if (n==0 || sw.ElapsedMilliseconds>10000) return 0.0;
                        total+=n;
                    }
                    if (buf[0]!=80 || buf[1]!=75 || buf[2]!=3 || buf[3]!=4) return 0.0;
                    return 512.0 / Math.Max(0.001,sw.Elapsed.TotalSeconds);
                }
            } catch (Exception) { return 0.0; }
        });
    }

    public static void Download(string url,string path) {
        var req=Open(url,20000);
        var sw=Stopwatch.StartNew();
        using(var res=(HttpWebResponse)req.GetResponse())
        using(var src=res.GetResponseStream())
        using(var dst=new FileStream(path,FileMode.CreateNew,FileAccess.Write)) {
            if(res.ResponseUri.Scheme!="https" || res.StatusCode!=HttpStatusCode.OK)
                throw new IOException("Invalid response");
            var buf=new byte[65536];
            int n,mb=0;
            while((n=src.Read(buf,0,buf.Length))>0) {
                if(dst.Length+n>64000000 || sw.Elapsed.TotalMinutes>8)
                    throw new IOException("Download limit reached");
                dst.Write(buf,0,n);
                if(dst.Length/1048576>mb) {
                    mb++;
                    Console.Write("\r  {0} MiB   {1:F0} KiB/s    ",mb,dst.Length/1024.0/sw.Elapsed.TotalSeconds);
                }
            }
            Console.WriteLine();
        }
    }
}
